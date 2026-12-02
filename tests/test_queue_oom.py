"""The experiment queue when a job runs out of memory (server/rft_queue.py).

On 2026-12-01 a queue job ran the machine out of memory. The kernel's OOM killer killed it, and
systemd then stopped the whole unit the job was in (OOMPolicy=stop): the terminal's scope that had
started the runner. The runner and the other jobs went with it, and nothing said "out of memory".
Now each job runs in a systemd scope of its own, the runner in one an OOM kill does not stop, and
a job whose scope the OOM killer ended is recorded as out of memory.

ScopeTest holds what starts a job and the runner, with systemd's answers faked, so it means the
same on a machine without systemd. With real scopes (skipped where `systemd-run --user --scope`
does not work): CancelTest, jobs cancelled as they start leave no scope behind; OutOfMemoryTest,
the referee, the incident, small. Nothing it allocates is outside a MemoryMax cap: the job that
runs out waits for a file the test makes once the kernel holds a cap on the job's own cgroup.

    python3 -m unittest tests.test_queue_oom -v
"""
import contextlib
import hashlib
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import types
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / "server"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SERVER))
import procs  # noqa: E402
import rft_queue  # noqa: E402
from test_queue import pair, wait_until  # noqa: E402

SCOPE = ["systemd-run", "--user", "--scope", "--quiet"]


def key_of(vault) -> str:
    """The vault's key in its units' names: the start of the SHA-1 of its resolved path."""
    return hashlib.sha1(str(Path(vault).resolve()).encode()).hexdigest()[:8]


class ScopeTest(unittest.TestCase):
    """What starts a job and the runner: in a systemd scope of their own where systemd-run --user
    --scope works, as plain processes where it does not. What would be started is recorded, and a
    process that ends at once runs in its place."""

    def setUp(self):
        self.root = procs.folder("rft-scope-")  # (the watcher starts here, before Popen is recorded)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.vault, self.work = self.root / "vault", self.root / "work"
        self.vault.mkdir()
        self.work.mkdir()
        pair(self.vault)
        self.key = rft_queue.vault_key(self.vault)
        self.started, self.codes = [], []
        real = subprocess.Popen

        def record(argv, **kw):
            self.started.append(list(argv))
            p = real(["sh", "-c", f"exit {self.codes.pop(0) if self.codes else 0}"], **kw)
            procs.watch(p)
            self.addCleanup(p.wait, 10)
            return p
        # rft_queue's own Popen only: subprocess.run (git, systemctl) stays the real one
        fake = types.SimpleNamespace(**{k: getattr(subprocess, k) for k in dir(subprocess) if not k.startswith("__")})
        fake.Popen = record
        patch = unittest.mock.patch.object(rft_queue, "subprocess", fake)
        patch.start()
        self.addCleanup(patch.stop)
        self.plain_runner = [sys.executable, str(Path(rft_queue.__file__).resolve()), "runner", "--vault", str(self.vault.resolve()),
                             "--idle", "1.0", "--every", "0.2"]

    def queue(self):
        return rft_queue.Queue(self.vault, probe=lambda: [], wake=lambda: None, clock=lambda: 1764680000.7)

    def systemd(self, there=True):
        return unittest.mock.patch.object(rft_queue, "scopes", lambda: there)

    def test_the_vault_key_is_its_resolved_paths_the_same_by_any_path_to_it(self):
        self.assertEqual(self.key, key_of(self.vault))
        (self.root / "link").symlink_to(self.vault)
        self.assertEqual(rft_queue.vault_key(self.root / "link"), self.key)
        self.assertEqual(rft_queue.vault_key(f"{self.vault}/"), self.key)
        self.assertNotEqual(rft_queue.vault_key(self.work), self.key)  # another vault on the machine

    def test_a_job_runs_in_a_scope_of_its_own_named_for_the_vault_the_job_and_its_start(self):
        q = self.queue()
        with self.systemd():
            q.add("E1", "python3 train.py", str(self.work), gpus=0)
            q.tick()
        unit = f"rft-{self.key}-q1-1764680000.scope"
        exit_file = str(self.vault / ".queue" / "run" / "q1.exit")
        self.assertEqual(self.started, [[*SCOPE, f"--unit={unit}", "bash", "-c", rft_queue.WRAP, "rft-job", "python3 train.py", exit_file]])
        j = q.find("q1")
        self.assertEqual(j["unit"], unit)
        # a name of this machine's, kept with the queue, not with the run's outputs
        self.assertNotIn("unit", json.loads((Path(j["out"]) / "rft-run.json").read_text()))

    def test_without_systemd_a_job_is_a_plain_process(self):
        q = self.queue()
        with self.systemd(False):
            q.add("E1", "python3 train.py", str(self.work), gpus=0)
            q.tick()
        self.assertEqual(self.started, [["bash", "-c", rft_queue.WRAP, "rft-job", "python3 train.py", str(self.vault / ".queue" / "run" / "q1.exit")]])
        self.assertNotIn("unit", q.find("q1"))

    def test_the_runner_runs_in_a_scope_an_oom_kill_does_not_stop(self):
        with self.systemd():
            self.assertTrue(rft_queue.ensure_runner(self.vault, idle=1.0, every=0.2))
        [argv] = self.started
        self.assertEqual(argv[:4], SCOPE)
        self.assertRegex(argv[4], rf"^--unit=rft-runner-{self.key}-\d+\.scope$")
        self.assertEqual(argv[5:], ["-p", "OOMPolicy=continue", *self.plain_runner])

    def test_where_systemd_run_fails_or_there_is_no_systemd_the_runner_starts_plain(self):
        self.codes = [1]  # systemd-run could not make the scope
        with self.systemd():
            self.assertTrue(rft_queue.ensure_runner(self.vault, idle=1.0, every=0.2))
        self.assertEqual([a[0] for a in self.started], ["systemd-run", sys.executable])
        self.assertEqual(self.started[1], self.plain_runner)
        self.started.clear()
        with self.systemd(False):
            self.assertTrue(rft_queue.ensure_runner(self.vault, idle=1.0, every=0.2))
        self.assertEqual(self.started, [self.plain_runner])

    def test_the_probe_is_asked_once_and_no_systemd_is_no_scope(self):
        self.addCleanup(setattr, rft_queue, "_scopes", rft_queue._scopes)
        asked = []

        def answer(code):
            def run(argv, **kw):
                asked.append(argv)
                return subprocess.CompletedProcess(argv, code, b"", b"" if code == 0 else b"Failed to connect to bus: No medium found")
            return run

        def missing(argv, **kw):
            raise FileNotFoundError("systemd-run")
        rft_queue._scopes = None
        self.assertTrue(rft_queue.scopes(answer(0)))
        self.assertTrue(rft_queue.scopes(answer(0)))
        self.assertEqual(asked, [[*SCOPE, "-p", "OOMPolicy=continue", "true"]])
        for run in (answer(1), missing):  # no user bus (a container, WSL), or no systemd at all (macOS)
            rft_queue._scopes = None
            self.assertFalse(rft_queue.scopes(run))

    def test_a_scope_that_ended_failed_is_read_then_let_go_by_its_name(self):
        unit, calls = f"rft-{self.key}-q2-1764680000.scope", []

        def systemctl(result):
            def run(argv, **kw):
                calls.append(argv)
                return subprocess.CompletedProcess(argv, 0, f"{result}\n" if "show" in argv else "", "")
            return run

        def missing(argv, **kw):
            raise FileNotFoundError("systemctl")
        self.assertEqual(rft_queue.scope_end(unit, systemctl("oom-kill")), "oom-kill")
        self.assertEqual(calls, [["systemctl", "--user", "show", "-p", "Result", "--value", unit],
                                 ["systemctl", "--user", "reset-failed", unit]])
        calls.clear()
        self.assertEqual(rft_queue.scope_end(unit, systemctl("success")), "success")
        self.assertEqual(len(calls), 1)  # nothing to let go
        self.assertEqual(rft_queue.scope_end(unit, missing), "")

    def test_a_job_whose_scope_the_oom_killer_ended_is_out_of_memory(self):
        """Gone with no exit code (systemd stopped its wrapper too), or with 137 (the wrapper wrote it
        first): out of memory when its scope's Result is oom-kill; lost, or its exit code, when not.
        A job that ended well, or that ran in no scope, is not asked about."""
        q, asked = self.queue(), []
        results = {"q1": "oom-kill", "q2": "oom-kill", "q3": "success"}

        def end(unit):
            asked.append(unit)
            return results[unit.split("-")[2]]
        q.pause(True)
        for exp in ("E1", "E2", "E3", "E4"):
            q.add(exp, "true", str(self.work), gpus=0)
        with self.systemd(), unittest.mock.patch.object(rft_queue, "scope_end", end):
            q.pause(False)
            q.tick()  # all four start; each process ends at once, with no exit code of its own
            (self.vault / ".queue" / "run" / "q2.exit").write_text("137\n")
            (self.vault / ".queue" / "run" / "q4.exit").write_text("0\n")
            self.assertTrue(wait_until(lambda: not q.read()["jobs"], q.tick))
        with self.systemd(False), unittest.mock.patch.object(rft_queue, "scope_end", end):
            q.add("E5", "true", str(self.work), gpus=0)
            self.assertTrue(wait_until(lambda: not q.read()["jobs"], q.tick))
        got = {j["id"]: (j["state"], j["exit"], j.get("reason")) for j in q.history()}
        self.assertEqual(got, {"q1": ("failed", None, rft_queue.OUT_OF_MEMORY), "q2": ("failed", 137, rft_queue.OUT_OF_MEMORY),
                               "q3": ("failed", None, rft_queue.LOST), "q4": ("done", 0, None), "q5": ("failed", None, rft_queue.LOST)})
        self.assertEqual(sorted(asked), [q.find(f"q{i}")["unit"] for i in (1, 2, 3)])
        self.assertTrue(rft_queue.OUT_OF_MEMORY.startswith("out of memory"))  # what the view and rft_jobs say it by


# ---------------------------------------------------------------- the referee: real scopes, a real OOM kill

START = "import sys; sys.path.insert(0, sys.argv[1]); import rft_queue; rft_queue.ensure_runner(sys.argv[2], idle=30, every=0.2)"
GIB = "x = bytearray(2**30); x[::4096] = b'1' * len(x[::4096])"  # 1 GiB, every page of it touched
CAP = 256 * 2 ** 20  # the most the job that runs out may hold
OUTER = 512 * 2 ** 20  # the most the unit the runner is started from may hold


def scopes_here() -> bool:
    try:
        return subprocess.run([*SCOPE, "true"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def cgroup_of(pid) -> str:
    """The process's cgroup, e.g. /user.slice/…/app.slice/rft-….scope; "" when it is gone."""
    try:
        lines = Path(f"/proc/{pid}/cgroup").read_text().splitlines()
    except OSError:
        return ""
    return next((line[3:] for line in lines if line.startswith("0::")), "")


def cap_of(cgroup) -> tuple[str, str]:
    """The cgroup's memory.max and memory.swap.max, as the kernel holds them ("max": no cap)."""
    def read(name):
        try:
            return (Path("/sys/fs/cgroup" + cgroup) / name).read_text().strip()
        except OSError:
            return ""
    return read("memory.max"), read("memory.swap.max")


def systemctl(*args):
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)


SCOPES_HERE = sys.platform.startswith("linux") and scopes_here()


@unittest.skipUnless(SCOPES_HERE, "systemd-run --user --scope does not work here")
class CancelTest(unittest.TestCase):
    """A job cancelled the moment it starts, while systemd-run still makes its scope, leaves no scope
    behind: killed then, systemd-run left the scope running with nothing in it, until the user's
    next login."""

    def test_jobs_cancelled_as_they_start_leave_no_scope(self):
        root = procs.folder("rft-cancel-")
        self.addCleanup(shutil.rmtree, root, True)
        vault = root / "vault"
        vault.mkdir()
        pair(vault)
        q = rft_queue.Queue(vault, probe=lambda: [], wake=lambda: None)
        units = []
        for k in range(12):  # cancelled 0 to 22 ms after it starts: systemd-run takes a few ms to ask for its scope
            jid = q.add(f"E{k + 1}", "sleep 30", str(root), gpus=0)["id"]
            q.tick()
            time.sleep(k * 0.002)
            units.append(q.find(jid)["unit"])
            q.cancel(jid, "at once")
        for unit in units:  # each made by this test: stopped by its name, whatever the outcome
            self.addCleanup(systemctl, "stop", unit)
        self.assertTrue(all(u.startswith(f"rft-{key_of(vault)}-") for u in units))
        left = lambda: [u for u in units if systemctl("show", "-p", "ActiveState", "--value", u).stdout.strip() != "inactive"]  # noqa: E731
        wait_until(lambda: not left(), timeout=10)
        self.assertEqual(left(), [])


@unittest.skipUnless(SCOPES_HERE, "systemd-run --user --scope does not work here")
class OutOfMemoryTest(unittest.TestCase):
    """The report's incident, small: of two jobs, one sleeps and one takes 1 GiB under a cap of
    256 MiB. The runner is started as a session starts it, from a process in a unit of its own
    capped at 512 MiB (before the fix the runner and its jobs stayed in that unit, as they stayed in
    the terminal's). The job that ran out ends alone, recorded as out of memory; the other runs on;
    the runner lives, and starts the next job."""

    def setUp(self):
        self.root = procs.folder("rft-oom-")
        self.addCleanup(shutil.rmtree, self.root, True)
        self.vault, self.work = self.root / "vault", self.root / "work"
        self.vault.mkdir()
        self.work.mkdir()
        pair(self.vault)
        self.q = rft_queue.Queue(self.vault, probe=lambda: [], wake=lambda: None)
        self.key = key_of(self.vault)
        self.outer = f"rft-test-oom-{os.getpid()}-{int(time.time())}.scope"
        self.units = [self.outer]  # the units this test made, itself or through the queue: stopped by their names at its end
        self.runner = None
        self.addCleanup(self.clean)

    def ours(self, unit) -> bool:
        return bool(unit) and (unit == self.outer or unit.startswith((f"rft-{self.key}-", f"rft-runner-{self.key}-")))

    def clean(self):
        """Whatever the outcome: the jobs still running cancelled (their process groups), the runner
        stopped, and each unit the test made stopped and let go, by its name."""
        jobs = self.q.read()["jobs"] + self.q.history()
        for j in jobs:
            if j["state"] == "running" and rft_queue.pid_alive(j.get("pid"), j.get("ticks")):
                with contextlib.suppress(rft_queue.QueueError):
                    self.q.cancel(j["id"], "test over")
        if self.runner and rft_queue.pid_alive(self.runner):
            with contextlib.suppress(OSError):
                if str(self.vault.resolve()) in Path(f"/proc/{self.runner}/cmdline").read_bytes().decode(errors="replace"):
                    os.kill(self.runner, signal.SIGTERM)
                    wait_until(lambda: not rft_queue.pid_alive(self.runner), timeout=10)
        for unit in dict.fromkeys(self.units + [j["unit"] for j in jobs if self.ours(j.get("unit"))]):
            systemctl("stop", unit)
            systemctl("reset-failed", unit)

    def running(self, *ids) -> bool:
        return all((self.q.find(i) or {}).get("state") == "running" for i in ids)

    def test_a_job_out_of_memory_ends_alone_and_the_runner_goes_on(self):
        go = self.work / "go"
        a = self.q.add("E1", "sleep 120", str(self.work), gpus=0, label="sleeps")["id"]
        b = self.q.add("E2", f'while [ ! -e {go} ]; do sleep 0.05; done; {shlex.quote(sys.executable)} -c "{GIB}"',
                       str(self.work), gpus=0, label="runs out")["id"]
        starter = procs.start([*SCOPE, f"--unit={self.outer}", "-p", f"MemoryMax={OUTER}", "-p", "MemorySwapMax=0",
                               sys.executable, "-c", START, str(SERVER), str(self.vault)])
        self.assertEqual(starter.wait(60), 0)
        self.assertTrue(wait_until(lambda: self.running(a, b), timeout=30), "the runner did not start both jobs")
        self.runner = int((self.vault / ".queue" / rft_queue.RUNNER_LOCK).read_text().split()[0])
        procs.watch(types.SimpleNamespace(pid=self.runner))
        runner_unit = cgroup_of(self.runner).rsplit("/", 1)[-1]
        if self.ours(runner_unit):
            self.units.append(runner_unit)
        ja, jb = self.q.find(a), self.q.find(b)
        for j in (ja, jb):
            procs.watch(types.SimpleNamespace(pid=j["pid"]))
            if self.ours(j.get("unit")):
                self.units.append(j["unit"])

        # B allocates only once the kernel holds a cap on its own cgroup: the unit it was started in,
        # or its own scope, capped now
        cgroup = cgroup_of(jb["pid"])
        unit = cgroup.rsplit("/", 1)[-1]
        self.assertTrue(unit == self.outer or (unit == jb.get("unit") and self.ours(unit)), f"job B runs in {cgroup}, not in a unit of this test's")
        if unit != self.outer:
            r = systemctl("set-property", "--runtime", unit, f"MemoryMax={CAP}", "MemorySwapMax=0")
            self.assertEqual(r.returncode, 0, r.stderr)
        mem, swap = cap_of(cgroup)
        self.assertTrue(mem.isdigit() and int(mem) <= OUTER and swap == "0", f"job B's cgroup is not capped: memory.max {mem!r}, memory.swap.max {swap!r}")
        go.touch()

        self.assertTrue(wait_until(lambda: not rft_queue.pid_alive(jb["pid"], jb["ticks"]), timeout=60), "job B did not end")
        wait_until(lambda: self.q.find(b)["state"] != "running", timeout=15)
        ja, jb = self.q.find(a), self.q.find(b)
        seen = {"B": (jb["state"], str(jb.get("reason") or "").split(":")[0]),
                "A runs": ja["state"] == "running" and rft_queue.pid_alive(ja["pid"], ja["ticks"]),
                "the runner runs": rft_queue.runner_alive(self.vault) and rft_queue.pid_alive(self.runner),
                "the runner's scope": runner_unit.startswith(f"rft-runner-{self.key}-")}
        c = self.q.add("E3", "echo after", str(self.work), gpus=0)["id"]
        wait_until(lambda: self.q.find(c)["state"] not in ("pending", "running"), timeout=15)
        seen["C"] = self.q.find(c)["state"]
        # B's failed scope let go (reset-failed), so failed scopes do not pile up
        seen["B's scope let go"] = bool(jb.get("unit")) and wait_until(
            lambda: systemctl("show", "-p", "ActiveState", "--value", jb["unit"]).stdout.strip() != "failed", timeout=5)
        self.assertEqual(seen, {"B": ("failed", "out of memory"), "A runs": True, "the runner runs": True,
                                "the runner's scope": True, "C": "done", "B's scope let go": True})


if __name__ == "__main__":
    unittest.main()
