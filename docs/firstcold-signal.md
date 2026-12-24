# UDR-FIRSTCOLD-WAIT01 · Observable child exits

## Pre-test decision

A review reported that an ignored SIGCHLD let a command returning 17
appear to have succeeded. Reproduce this on an isolated Linux CPython
3.12 process at `a23d6273`, including a worker thread, the outer and
inner launch path and the fresh family supervisor. No real CLI, cold
build, benchmark or timing experiment. Keep the original measurement
source unchanged. CPU share remains unmeasured and algorithm proofs
are unaffected.

Require the default waitable disposition before any supervised command,
reference version check and lane pool startup. Do not rewrite inherited
signal state in any thread. Test inherited ignore, custom handlers,
native auto-reaping despite a Python-level default and missing wait
status. Include direct zero, 17, signal and timeout controls. A refused
launch must leave no false successful receipt and no child marker.
A missing status after launch is unknown. Verify that clean synthetic
captures and adverse launch records continue to be distinguished.


Add a deterministic lane fault before the first reproduction. Hold
one issued synthetic cell open. Fail another lane during stream open,
completion append or close. Resume the first cell only after the failed
lane has returned. Require the in-flight result to remain, its next
cell to stay unissued, no complete dispatch total, and the original
stream exception to reach the caller.


## Findings and limits

Under Linux x86-64 glibc 2.35 and CPython 3.12.2, a synthetic child
wrote 17 then exited 17. With inherited ignore or native
`SA_NOCLDWAIT`, the original main and pool waits each reported 0 and
`ok`. A custom Python handler alone still yielded 17 in this example.
The original subreaper reset the disposition before launching. An
independent test consumed a child's real status before the watcher's
wait. Both timed and untimed waits then failed to report the loss.
[Linux waitpid](https://man7.org/linux/man-pages/man2/waitpid.2.html)
can report ECHILD in these conditions and
[CPython 3.12.2 subprocess](https://github.com/python/cpython/blob/v3.12.2/Lib/subprocess.py#L2000-L2030)
can synthesize a status of zero.

The launch guards read the Python disposition and
[libc sigaction](https://man7.org/linux/man-pages/man2/sigaction.2.html).
The latter additionally rules out native auto-reaping with a default
handler. Launch support here requires the tested Linux x86-64 glibc
ABI. The guard does not change any signal dispositions. It applies at
session entry, before the version check and pool, in the supervisor,
and through `watch` at each direct launch. The watcher now uses
PID-specific `waitpid`. Missing kernel status propagates as an exception,
preserving the start and logs with no completed wait receipt.

A fault during stream open, terminal append or close previously allowed
a peer to issue the next cell even after the failed lane returned.
An escaping lane exception now stops issue under the existing decision
lock before that lane completes. A cell already marked issued may still
finish. No complete dispatch total is written after an escaping error.
Log I/O failure can itself prevent skip records. Never infer a terminal
state from an absent entry.

The timing worker, raw CLI wait and release code are unchanged. The
additional checks are outside the measurement interval. Continued
exclusive ownership of each child, unchanged signal state inside the
original worker, and no competing reaper during dispatch remain required.
This evidence concerns supervision only. It cannot reconstruct old
missing statuses. Reapprove the three changed collector sources before
any real comparison. No change to the receipt schema.


## Rehearsal

On one low-priority CPU with CPython 3.12.2, run from the repository root.
Except `tests/test_current_receipt.py`, these tests are private records,
not included in this release.

```sh
python3.12 -B -m pytest -p no:cacheprovider -q --tb=short -s \
  tests/test_firstcold_signal.py tests/test_firstcold_timeout.py \
  tests/test_firstcold_pairs.py tests/test_firstcold_receipt.py \
  tests/test_firstcold_profile_release.py tests/test_paired_exits.py \
  tests/test_current_pairs.py tests/test_current_receipt.py
```

The first 18 adverse cases failed on the original code. Both subsequent
consumed-status controls failed there as well. With the fix at
`86fe02d2`, 162 tests passed. The private log and source digest manifest
has SHA-256 `caa55f918523316beda40e547d63af0e8f5b508f6df6efbb7886a24dd08e5af1`.
The manifest binds the final test file. The first run preceded addition
of the two consumed-status cases and the ABI assertion in their companion
native fixture.
