# Project Accelerator I — first integrated milestone

## Purpose and scope

Accelerator is an opt-in observation, qualification and optimization layer over existing Atelier Core and Virtuoso. It must reduce controllable cost per creator-accepted minute without silently degrading quality. No actual cost ledger from a completed production was available: the 90% goal remains unmeasured. Do not infer render or monetary speedup from a synthetic Core benchmark.

### Implemented

- Core's existing Runtime now processes an incremental ready queue, checking cached receipts and actual dependency reads and independently verifying eligible final receipts. No alternative production executor. Single trusted operator only; no concurrent filesystem mutation contract.
- Virtuoso's optional --measure writes a new per-run observation JSON under its run cache, including attempts, reused jobs, wall time, parent CPU time and the normal receipt audit. Child CPU time, device placement, power, external billing and acceptance remain unknown unless measured separately. --prioritize orders ready work by estimated downstream job lengths (unit estimates by default), not by an autonomous device scheduler. No new arbitrary execution interfaces.
- Hardware inventory extends the existing hardware probe, and recognizes optional runtime installations and Windows devices. Inventory is not qualification. Missing bpy is represented explicitly.
- CPU numerical probe and explicit OpenVINO CPU/GPU/NPU numerical probe, without automatic fallback, plus bounded FFmpeg encoder/decoder probe. OpenVINO devices and ORT provider listings do not establish model execution. FFmpeg output decode does not prove actual hardware residency.
- Pinned local DINOv2 feature adapter compatible with the existing Neural Academy's 384-dimensional embedding plus 15 RGB stats. No model downloads. Persistent sessions, bounded per-session exact-image feature cache, explicit backend, ORT profiling with CPU node fallback reporting, OpenVINO execution-device property. Feature agreement is not held-out visual task accuracy; compare with CPU and review before production use.
- Local frame scan performs inexpensive RGB diagnostics for every input PNG, hashes exact input content, reuses identical image decodes, preserves mandatory frames and selects bounded review candidates. A separate registered research-only accelerator_review route consumes an exact city plan plus its verified native review ZIP and selects every independent camera; no cross-camera temporal score.
- Cost accounting takes operator-supplied external, energy, tariff and other controllable expenses and only normalizes to accepted minutes when categories are known and quality acceptance is explicit. Unknown values stay unknown. The supplied comparison assumes costs are matched and complete, not automatically verified billing or creator approval.
- No existing renderer, quality preset, character, art asset or approved media was changed. No automatic lower-quality fallback, no paid APIs, no dependency installations.

## Local qualification

Use the reviewed project-accelerator checkout and the existing Python environment. Do not install bpy and competing neural runtimes into one environment. Run neural qualification in the existing optional AI environment with the pinned model, or a separately reviewed compatible OpenVINO environment.

```powershell
$py = "$HOME\Atelier\.venv\Scripts\python.exe"
& $py -m unittest discover -s tests -p "test_accelerator*.py" -v
& $py -m unittest discover -s tests -p "test_core.py" -v
& $py -m unittest discover -s tests -p "test_virtuoso*.py" -v
& $py -m production.accelerator inventory
& $py -m production.accelerator cpu
& $py -m production.accelerator encoder libx264
& $py -m production.accelerator_benchmark
```

Encoder candidates, only if present locally, are h264_amf, h264_qsv, h264_nvenc and h264_videotoolbox. Do not replace the approved encoder based solely on this synthetic test. On Intel systems with a compatible OpenVINO runtime and driver, qualify explicit devices using production.accelerator openvino CPU, GPU or NPU; a failed compile is evidence of unsupported execution, not a reason to silently switch devices.

For model qualification, supply the existing pinned model path, explicit backend (e.g. ort:DmlExecutionProvider or ov:NPU) and 1–8 reviewed local images; run `python -m production.accelerator neural MODEL BACKEND IMAGE...`. CPU and candidate sessions run separately. Check observed execution, node fallback, setup/uncached/cache timing and feature comparisons. The model is the Neural Academy DINOv2-small ONNX pinned to SHA-256 83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea.

Use `python -m production.accelerator review FRAME_FOLDER --mandatory shot_0001.png --limit 12` on one ordered, zero-padded frame sequence. Review all important beats, not just selected images. The tool does not prove complete frame coverage or detect semantic faults.

For actual measured planning, compile benchmarks/virtuoso-plan.json using production.virtuoso compile, review its approval_digest and execute the ordinary Virtuoso run with --measure --expected DIGEST --execute. Repeat with the same run ID for a warm run. The approved native research recipe benchmarks/accelerator-review.json adds local review diagnostics, and still requires --mode research, approval pin and explicit execution. A render failure must remain a failure.

## Evidence and limits

24 tests passed in an isolated Linux Python subset with exact new module/test blobs and a copied Core canonical/digest implementation. CPU and FFmpeg actually ran. Neural cache tests used fake inference; native review tests used synthetic ZIP/PNG fixtures. No bpy, OpenVINO, ONNX Runtime or private model available in that environment. Full repository, Virtuoso integration, actual native camera review, GPU/NPU, production visuals, memory contention and end-to-end cost comparisons require local qualification. A Pillow getdata deprecation warning appeared under the newer test environment; the repository pins Pillow 11.3.

The 48-job verification comparison used 256 KiB distinct synthetic artifacts, three runs per algorithm. Prior Core loop reproduced from the pinned Virtuoso revision: median 0.37018 s, 1176 artifact reads, 308281344 bytes verified. Incremental Core: median 0.04444 s, 48 reads, 12582912 bytes verified, identical receipt/artifact hashes. 8.33x speedup and 95.9% fewer verification reads in this particular synthetic independent-job workload. Real render costs may dominate.

CPU NumPy 2.3.5, five logical threads exposed, synthetic matrix maximum absolute error 5.58e-6, median 43.9 microseconds (reference computation already ran; not cold startup). FFmpeg libx264 encoded and decoded all 24 synthetic 320x180 frames; one measured encode invocation 0.142 s, 30566 bytes. No hardware encoder, GPU/NPU or visual quality claim.

## Next gates

Actual device qualification and matched production cost records; native scene/asset persistence and rendering benchmarks; resource-aware concurrent workers and memory budgets; hardware encoding comparisons; held-out local model task accuracy; optional local LLM structured recipe operator; quality-gated rendering/temporal research; Academy observations and prediction. No promotion or 90% claim before matched accepted production comparisons.

## Research references

- Blender 4.5 GPU rendering: https://docs.blender.org/manual/en/4.5/render/cycles/gpu_rendering.html
- Blender 4.5 performance/persistent data: https://docs.blender.org/manual/en/4.5/render/cycles/render_settings/performance.html
- ONNX Runtime Python API and profiling: https://onnxruntime.ai/docs/api/python/api_summary
- OpenVINO NPU: https://docs.openvino.ai/2026/openvino-workflow/running-inference/inference-devices-and-modes/npu-device.html
- OpenVINO device properties: https://docs.openvino.ai/2026/openvino-workflow/running-inference/inference-devices-and-modes/auto-device-selection.html

The implemented probe uses direct device compilation and device reporting rather than AUTO; no research paper performance is asserted as Atelier evidence.
