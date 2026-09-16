---
name: local-data-art
description: Turn measured data into explicitly artistic visuals and local-model prose for Omarchy desktop tools, while retaining source timestamps and uncertainty. Use for data-inspired creative features, not scientific analysis or predictions.
catalog: public
---

# Local data into art

Keep observations, authored artistic mappings, and model output distinguishable. The machine can contribute artistically without pretending the artwork is a measurement.

## Ground the source

Inspect actual feed schemas rather than copying old examples. Validate timestamp, numeric range, finite values, units, and relevant quality flags. Age data from observation time, not download time. Cached observations may remain visible after failure with explicit stale status.

For station charts, retain station/date and original source scale. Reference frequencies are not live readings; image brightness is not a new fundamental frequency. Do not claim image interpretation when only metadata was provided to the model.

## Give the model an artistic palette

Freeze the input snapshot. Map fresh measurements into clearly authored creative cues, retaining the mapping and source values with the result. Earth Resonance uses Kp for line weight, solar wind for ribbon movement, Bz for direction on a canvas, and X-ray flux for imagined light. These thresholds are artistic choices, not new scientific classifications. Stale or missing inputs produce neutral cues.

In the verified local Qwen run, a prompt containing raw metrics still produced a misleading compass explanation despite instructions to write metaphor. Sending only the derived visual palette produced an imagined painting and drawing invitation. Use this approach when scientific explanation is not the task. Inspect real generated output; prompt wording alone does not establish compliance. A lexical check can catch some deviations but is not factual validation.

Keep local generation bounded and observable: on-demand unless the user requests automation, one active job per feature, explicit running/error/completed states, timeout and output limit, and a dated result. Reuse a verified installed local model rather than downloading one by default. An unavailable model is an error state, not an excuse to label canned text as AI output.

For a local HTTP generation endpoint, keep it loopback-only and prevent web pages from starting work through unauthenticated cross-origin requests. Follow the actual session's authorization and resource constraints.

Evidence and maintained implementation: Earth Resonance native AI session, the widget's local generation server. The tested model was `qwen3.5:4b` on 2026-09-09; verify availability and performance again when needed.
