# Learn the project in 20 minutes

The initial project is AI-assisted. Run it and make your own small improvement before using this as a portfolio discussion.

1. **Understand the task (3 min):** Read `benchmarks/core.json`. In request deduplication, preserving the first record matters if a later duplicate might overwrite an already processed request. Identify what should happen for case-sensitive IDs.
2. **Reproduce (4 min):** Run the baseline and reference commands in the README. Inspect the baseline report; distinguish wrong outputs from candidate exceptions.
3. **Experiment (5 min):** Make a copy of the reference candidate named `candidates/my_candidate.py`. Change the interval merge comparison from `<=` to `<`. Run it under a new label and compare against the reference. Which test fails and why?
4. **Repair (4 min):** Restore the correct comparison. Add a test case with three intervals that touch in sequence, using the JSON schema already shown. Run both versions against the new benchmark; comparisons will reject old and new benchmark versions, which is intentional.
5. **Review (4 min):** Open the HTML scorecard and verify the hashes and expected/actual evidence. Write your own notes describing the observed regression, what fixed it, and any limitations.

## Interview topics to practice (not scripted answers)

- Explain the difference between a unit test and a benchmark test suite.
- Explain why incorrect output, exceptions, and timeouts are distinct.
- Explain reproducibility: why compare matching benchmark digests?
- Describe the limits of a subprocess isolation model and what a production sandbox would need.
- Describe your own experiment and what you changed. Be clear that the initial project was created with AI help.

No employer-specific task, personal data, or proprietary code is included.
