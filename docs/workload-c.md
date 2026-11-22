# Running workload C on several machines

C costs about a minute per repo, so the full population of 9,935 repos takes days on one machine. Any number of hosts can
share it, but two is the simple case: one works from the front of the shared order, the other from the back, and neither
needs to talk to the other. Pick a distinct `--host` name for each; it names the output file.

## Resources

Measured on the first runs. A repo takes about a minute per worker, median, including the clone and three queries.

| Host | Settings | Throughput | Memory |
|---|---|---|---|
| 4 vCPU, 8 GB Linux server | 1 worker, 3 threads, `--ram 2000` | about 45 repos/h | capped at 3.5 GB by the systemd scope |
| 16-core laptop, 32 GB, Windows 11 | 4 workers, 4 threads, `--ram 3000` | 110 to 200 repos/h | 3.7 GB peak for all CodeQL processes in a 3-worker pilot |

Clones and databases are deleted after each repo, so disk use stays at a few GB. The CodeQL
bundle takes 2 GB. The runner stops claiming repos when free disk drops below `--min-free-gb` (default 10), and on Windows also when
the system drive has less than 3 GB.

## Linux host without root

```sh
TCP_SSH=user@host bash server/push.sh                    # from your machine: copies code, not results
ssh user@host 'bash tc-probe/server/setup.sh --with-c'   # Node, bun, uv, Python, CodeQL under tc-probe/tools
ssh user@host 'cd tc-probe && bash server/start_codeql.sh 24 server back 1 3 2000'
ssh user@host 'cd tc-probe && tmux new -d -s tcp-sup "bash server/supervise.sh server back"'
ssh user@host 'bash tc-probe/server/status.sh'
```

`start_codeql.sh` runs the fixture gate first and refuses to start if it fails. The run goes into a `systemd-run` scope
with a memory cap and `OOMPolicy=continue`, its processes get `oom_score_adj` 1000, and it runs under `nice`, so on a
shared server the kernel kills the probe before anything else. The supervisor restarts it if the tmux session dies before
the deadline; the runner skips repos already recorded.

## Windows host

Use a drive with room (the run writes clones, databases and temp files under the checkout). Then:

```bat
python tcprobe.py setup --codeql --artifact
python tcprobe.py fixture
windows\run_codeql.cmd <deadline epoch> laptop front 4 4 3000
```

For an unattended run, register `windows\run_codeql.cmd` with Task Scheduler (allow start on batteries, no time limit
under 30 h), disable sleep on AC power, and pause Windows Update. A Defender exclusion for the checkout folder speeds up
extraction considerably. The script restarts the runner after a crash, up to 20 times.

## Watching

```sh
python tcprobe.py status                          # local heartbeats
python tcprobe.py pull --ssh user@host            # fetch the remote host's records and heartbeat
python tcprobe.py dashboard --serve               # live view on http://127.0.0.1:8765, refreshes every 60 s
```

To watch a server's dashboard without copying files, run `python tcprobe.py dashboard --serve` there and forward the port:
`ssh -L 8765:127.0.0.1:8765 user@host`. The server binds to 127.0.0.1 only.

## After the deadline

```sh
python tcprobe.py pull --ssh user@host
python tcprobe.py merge      # host equivalence, gaps, results/retry_on_linux.txt
scp results/retry_on_linux.txt user@host:tc-probe/results/
ssh user@host 'cd tc-probe && .venv/bin/python tcprobe.py codeql --host server-retry --repos-file results/retry_on_linux.txt'
python tcprobe.py pull --ssh user@host --host server-retry
python tcprobe.py scrub     # home and checkout paths out of results/*.jsonl
python tcprobe.py report && python tcprobe.py dashboard
```

`merge` keeps, for each repo, the newest-schema ok record, so a retry replaces a Windows checkout failure. A host name ending
in `-retry` marks a retry run: it counts as Linux and is left out of the gap check. Equivalence
compares only records at the same commit.
