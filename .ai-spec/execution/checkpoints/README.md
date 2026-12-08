# Checkpoints

A checkpoint is a resume snapshot, written before a session that may run out
of context ends, so the next session continues without re-deriving the work.

Name checkpoints `CHECKPOINT-###.yaml` and record: the work item, the branch
and commit, what is complete, what is in progress, the next step, open
questions, and the last real test run. Point `current.yaml` at the latest one.
