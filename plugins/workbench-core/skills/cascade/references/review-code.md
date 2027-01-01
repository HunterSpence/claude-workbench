Review one code change before it merges: `git diff <range>` (`git log <range>` gives the author's intent). <what the change does and what a miss costs> An AI agent wrote it and its own tests pass, so the defects left are the ones it did not think of. Find those.

How to work
- Read every changed file in full, then the callers, the sibling code paths and whatever consumes the changed values. Keep going after the first finding: aim for a verdict on every changed function.
- The commit message, comments, docstrings and tests say what the author believed. Treat none of them as proof.
- Run the code. For every changed parser, pattern, check or decision, call it with inputs the author did not test: a realistic variant the author would have wanted handled, a near miss, an empty or missing value, the boundary, a hostile one. A wrong output you produced beats an argument. Tests: <test command>.

Defects we have shipped before, so check each one that applies
1. A new check covers one path, and a sibling path, a fallback or an earlier return reaches the same effect without it; or the new function or state is never reached at all.
2. Something decides from a value the checked party controls (a label, a page, a third-party list, the candidate answer itself).
3. A check and the code after it read the same text differently: other spelling, unit, encoding, order of clean-up, or part of the string.
4. A pattern or word list that is too narrow for real wording, or an exemption that is too wide.
5. A page, job or service read before it is ready, cut short, signed out, or showing another item than the one asked for.
6. A setting, limit or format that an outside service, the deploy script or the running container does not accept or never receives.
7. Rows, caches or messages from before this change that the new rule misreads or strands.

Constraints: this repository is self-contained; read nothing outside it, no network. Change nothing in it; scratch files go in the temp directory.

Reply with at most 10 findings, worst first, no praise and no style remarks. Each: severity (critical / high / medium), file:line, the exact input or situation, the wrong result, the smallest fix, and REPRODUCED (you ran it) or TRACED (you followed the code). Drop anything you can neither reproduce nor trace. If nothing is wrong, say so and list what you ran.
Then one line `DESIGN:`, saying whether the findings share one cause that a simpler design would remove, and which.
