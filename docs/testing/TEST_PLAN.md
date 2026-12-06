
# ESINOS — Test Plan

> Educational Operating System Simulator  
> Testing strategy, validation procedures, and release acceptance criteria.

---

## 1. Purpose

This document defines the testing and validation strategy
for the ESINOS application.

The primary objectives are to ensure:

- Algorithm correctness.
- Mathematical accuracy.
- Input validation.
- Simulation consistency.
- Application reliability.
- Data integrity.
- Session isolation.
- Interface usability.
- Regression prevention.
- Reproducible validation.

Testing covers both individual simulation engines
and the complete integrated application.

---

## 2. Testing Environment

| Component | Configuration |
|---|---|
| Language | Python 3.14 |
| Development environment | Ubuntu / WSL |
| Testing framework | pytest |
| Static analysis | Ruff |
| Coverage analysis | Coverage.py |
| Dependency isolation | Python virtual environment |
| Test directory | tests/ |
| Source directory | code/ |
| Application entry point | code/main.py |

Development dependencies are managed through
`requirements-dev.txt`.

Additional analysis tools must be available before
executing linting or coverage commands.

---

## 3. Testing Strategy

ESINOS uses several complementary testing approaches.

| Test type | Objective |
|---|---|
| Unit testing | Validate individual functions and classes |
| Integration testing | Validate interactions between components |
| End-to-end testing | Validate complete application workflows |
| Boundary testing | Verify minimum and maximum supported values |
| Negative testing | Verify rejection of invalid inputs |
| Mathematical testing | Verify numerical results |
| Randomized auditing | Validate behavior across reproducible scenarios |
| Persistence testing | Verify stored data across sessions |
| Corruption testing | Detect inconsistent disk structures |
| Fault injection | Verify recovery from simulated failures |
| Interface testing | Validate terminal reports and layouts |
| Regression testing | Detect unintended behavioral changes |
| Static analysis | Detect source code quality issues |
| Coverage analysis | Identify insufficiently tested code |

Randomized tests should use deterministic seeds
to ensure reproducible results.

Tests must remain independent and must not depend
on their execution order.

---

## 4. Test Suite Organization

```text
tests/
├── core/
├── filesystem/
│   ├── analysis/
│   ├── metadata/
│   ├── operations/
│   └── storage/
├── integration/
│   ├── application/
│   ├── filesystem/
│   ├── memory/
│   └── scheduling/
├── memory/
│   ├── allocation/
│   ├── paging/
│   ├── performance/
│   ├── replacement/
│   ├── tlb/
│   └── virtual/
│   └── test_step_explorer.py
└── scheduling/
    ├── fcfs/
    ├── models/
    ├── priority/
    ├── reports/
    ├── round_robin/
    └── sjf/
```

Package initialization files and generated caches
are omitted from this diagram.

The test structure follows the responsibilities
of the application architecture.

---

## 5. Environment and Application Startup

### ENV-01 — Application Startup

Verify:

- Successful application initialization.
- ESINOS title displayed.
- Main menu displayed.
- No unhandled exceptions.
- Successful application exit.

Execution:

```bash
printf '0\n' | python -B code/main.py
```

Expected exit status: `0`.

### ENV-02 — Test Discovery

Verify:

- pytest configuration is recognized.
- Test modules are discovered.
- Source packages are importable.
- No test collection errors occur.

Execution:

```bash
python -B -m pytest --collect-only -q -p no:cacheprovider
```

### ENV-03 — Dependency Validation

Verify:

- Required packages are installed.
- Package dependencies are compatible.
- No missing runtime dependency exists.

Execution:

```bash
python -m pip check
```

---

## 6. CPU Scheduling Tests

### CPU-01 — Scheduling Data Models

Components:

- `scheduling/models/process.py`
- `scheduling/models/result.py`
- `scheduling/models/summary.py`

Validation scenarios:

- Valid process creation.
- Invalid process identifiers.
- Invalid arrival times.
- Invalid burst times.
- Invalid priority values.
- Default priority configuration.
- Valid and invalid Gantt intervals.
- CPU idle segments.
- Scheduling result consistency.
- Process and result immutability.
- Duplicate process identifiers.
- Scheduling summary validation.

### CPU-02 — FCFS Scheduling

Validation scenarios:

- Standard FCFS scheduling.
- Stable arrival-time ordering.
- Simultaneous arrivals.
- Unsorted process input.
- Single-process workloads.
- CPU idle intervals.
- Non-preemptive execution.
- Invalid input rejection.
- Input preservation.
- Randomized reference comparisons.

### CPU-03 — SJF Scheduling

Validation scenarios:

- Shortest available process selection.
- Non-preemptive execution.
- Deterministic tie-breaking.
- Simultaneous arrivals.
- Delayed process arrivals.
- CPU idle intervals.
- Large arrival timestamps.
- Randomized reference comparisons.

### CPU-04 — Round Robin Scheduling

Validation scenarios:

- Valid and invalid quantum values.
- FIFO ready queue behavior.
- Process preemption.
- Multiple execution intervals.
- Remaining burst time tracking.
- Arrival handling at quantum boundaries.
- Stable arrival ordering.
- First response time.
- Final process completion.
- CPU idle intervals.
- FCFS equivalence with sufficiently large quantum.

### CPU-05 — Priority Scheduling

Validation scenarios:

- Lower numerical value representing higher priority.
- Selection among available processes.
- Non-preemptive execution.
- Deterministic tie-breaking.
- Delayed process arrivals.
- CPU idle intervals.
- FCFS equivalence when priorities are equal.
- Randomized scheduling scenarios.

### CPU-06 — Scheduling Performance Metrics

Verify:

- Waiting time.
- Turnaround time.
- Response time.
- Average waiting time.
- Average turnaround time.
- Average response time.
- CPU busy time.
- CPU idle time.
- Makespan.
- CPU utilization.

Fundamental invariants:

```text
Turnaround Time = Completion Time - Arrival Time

Waiting Time = Turnaround Time - Burst Time

Response Time = Start Time - Arrival Time

Makespan = CPU Busy Time + CPU Idle Time
```

Scheduling metrics must remain consistent with
the generated execution timeline.

### CPU-07 — Scheduling Reports

Verify:

- Process result tables.
- Correct process metrics.
- Gantt chart generation.
- Chronological execution intervals.
- CPU idle interval representation.
- Long process identifiers.
- Large numerical values.
- Plain-text report accuracy.
- Visual report rendering.
- Summary preservation.

### CPU-08 — Unified Four-Way Comparison

The consolidated comparison must support:

- FCFS.
- SJF.
- Round Robin.
- Priority Scheduling.

Validation scenarios:

- Identical workloads across all algorithms.
- Correct performance metrics.
- Correct execution order.
- Correct Round Robin execution intervals.
- Configurable quantum.
- Best-performing algorithm selection.
- Equal-performance ties.
- CPU idle intervals.
- Invalid scheduling summaries.
- Invalid quantum values.
- Different workload rejection.
- Input and summary preservation.

The retained comparison module is:

`code/esinos/ui/scheduling/reports/comparison_four.py`

Historical two-way and three-way comparison tests
are retired when their corresponding functionality
is removed.

Relevant validation scenarios must be preserved
in the consolidated test suite.

### CPU-09 — Custom Scheduling

Verify:

- Custom process input.
- Valid process configuration.
- Invalid input recovery.
- Algorithm selection.
- Configurable Round Robin quantum.
- Four-way custom comparison.
- Return to the main menu.

### Reference Scheduling Scenario

| PID | Arrival | Burst |
|---|---:|---:|
| P1 | 0 | 5 |
| P2 | 1 | 3 |
| P3 | 2 | 1 |

Round Robin quantum: 2.

Expected results:

| Algorithm | Average WT | Average TAT | Average RT |
|---|---:|---:|---:|
| FCFS | 3.33 | 6.33 | 3.33 |
| SJF | 2.67 | 5.67 | 2.67 |
| Round Robin | 3.33 | 6.33 | 1.00 |

These values provide a deterministic reference
for scheduling correctness.

Priority Scheduling is verified using additional
workloads containing explicit priority values.

---

## 7. Memory Management Tests

### MEM-01 — Contiguous Memory Allocation

Validation scenarios:

- Valid memory block creation.
- First Fit allocation.
- Best Fit allocation.
- Worst Fit allocation.
- Exact-fit allocation.
- Insufficient memory rejection.
- Memory release.
- Adjacent free-block coalescing.
- External fragmentation.
- Duplicate allocation rejection.
- Memory capacity preservation.
- Randomized allocation and release operations.

Fundamental invariant:

```text
Total Memory = Used Memory + Free Memory
```

### MEM-02 — Paging and Address Translation

Validation scenarios:

- Valid page table entries.
- Page-to-frame mapping.
- Page unmapping.
- Invalid page numbers.
- Invalid frame numbers.
- Invalid logical addresses.
- Page boundary conditions.
- Offset preservation.
- Physical address calculation.
- Unmapped page fault detection.

Reference configuration:

```text
Page size:        128 bytes
Logical address:  275
Page number:      2
Offset:           19
Mapped frame:     3

Physical address = 3 × 128 + 19
Physical address = 403
```

Expected physical address: `403`.

### MEM-03 — Page Replacement

Supported algorithms:

- FIFO.
- LRU.
- OPT.

Validation scenarios:

- Initial empty frames.
- Page hits.
- Page faults.
- Frame allocation.
- Page eviction.
- Repeated references.
- Single-frame configurations.
- Sufficient frame capacity.
- Invalid reference sequences.
- Invalid frame capacities.
- Replacement policy comparison.
- Belady's anomaly.
- Deterministic execution.

Fundamental invariants:

```text
Total References = Page Hits + Page Faults

Hit Rate + Fault Rate = 100%
```

### Reference Replacement Scenario

Reference sequence:

```text
7 0 1 2 0 3 0 4 2 3 0 3 2
```

Frame capacity: 3.

Expected results:

| Algorithm | Page Faults | Page Hits |
|---|---:|---:|
| FIFO | 10 | 3 |
| LRU | 9 | 4 |
| OPT | 7 | 6 |

### Belady's Anomaly Reference

Reference sequence:

```text
1 2 3 4 1 2 5 1 2 3 4 5
```

Expected FIFO results:

| Frame capacity | Page faults |
|---|---:|
| 3 | 9 |
| 4 | 10 |

Increasing the frame capacity produces an additional
page fault in this reference scenario.

### MEM-04 — Virtual Memory

Validation scenarios:

- Demand paging.
- Automatic page loading.
- Automatic page fault handling.
- FIFO and LRU replacement.
- Offline OPT simulation.
- Physical frame allocation.
- Automatic page table updates.
- Valid logical-to-physical translation.
- Correct eviction handling.
- Page table and frame consistency.
- Independent simulation sessions.
- Invalid configuration rejection.

### MEM-05 — Translation Lookaside Buffer

Validation scenarios:

- Valid TLB entries.
- Configurable TLB capacity.
- FIFO cache replacement.
- LRU cache replacement.
- TLB hits and misses.
- Mapping insertion.
- Cache eviction.
- Mapping invalidation.
- Cache clearing.
- Statistics reset.
- RAM and TLB policy independence.
- Prevention of stale mappings.
- Virtual memory integration.

Fundamental invariant:

```text
Total TLB Lookups = TLB Hits + TLB Misses
```

Reusing a physical frame must not leave an obsolete
TLB mapping pointing to that frame.

### MEM-06 — Effective Access Time

Validation scenarios:

- Valid TLB hit rates.
- Valid page fault rates.
- Valid latency values.
- Invalid probability rejection.
- Invalid latency rejection.
- Access time without TLB.
- Access time with TLB.
- Page fault penalty calculation.
- Simulation-based probability extraction.
- Saved time calculation.
- Latency reduction.
- Speedup.
- Break-even behavior.
- Performance degradation detection.
- Numerical stability.

Reference configuration:

```text
Memory access time: 100 ns
TLB lookup time:     10 ns
TLB hit rate:        80%
Page fault rate:      0%
```

Expected results:

| Metric | Expected value |
|---|---:|
| EAT without TLB | 200 ns |
| EAT with TLB | 130 ns |
| Saved time | 70 ns |
| Latency reduction | 35% |

### MEM-07 — Step Explorer

Validation scenarios:

- Step-by-step navigation.
- Previous and next step.
- Restart simulation trace.
- Direct step selection.
- Invalid step rejection.
- Frame state inspection.
- TLB state inspection.
- Cumulative statistics.
- Return to the calling laboratory.
- Simulation result preservation.

---

## 8. File System Tests

### FS-01 — Virtual Disk

Verify:

- Correct disk image creation.
- Exact disk image size.
- Valid read operations.
- Valid write operations.
- Invalid offset rejection.
- Invalid operation boundaries.
- Reopening existing images.
- Protection of existing disk images.

### FS-02 — Superblock and Serialization

Verify:

- Correct file system magic.
- Supported format version.
- Little-endian binary encoding.
- Correct metadata offsets.
- Correct serialized record sizes.
- Invalid binary structure rejection.
- Invalid disk configuration rejection.

### FS-03 — Block Bitmap

Verify:

- Free block detection.
- Block allocation.
- Block release.
- Allocation count.
- Available block count.
- Invalid block index rejection.
- Correct binary serialization.

### FS-04 — Inodes and Root Directory

Verify:

- Inode allocation.
- Inode release.
- Direct block pointer validation.
- File size validation.
- Directory entry serialization.
- Filename validation.
- Duplicate filename rejection.
- Valid directory-to-inode references.
- Inode table capacity enforcement.

### FS-05 — File Operations

Verify:

- File creation.
- Empty file creation.
- File reading.
- File content replacement.
- File expansion and reduction.
- File deletion.
- File listing.
- Non-contiguous block allocation.
- Storage exhaustion handling.
- Maximum file size enforcement.
- Maximum file count enforcement.
- Missing file rejection.
- Failed operation safety.

### FS-06 — Persistence

Verify:

- File contents survive disk reopening.
- Metadata survives application restart.
- Allocated blocks remain consistent.
- Existing images are not overwritten accidentally.
- Failed persistence operations preserve valid data.
- Temporary persistence files are handled safely.

### FS-07 — Storage Statistics

Verify:

- Used and free data blocks.
- Allocated and available inodes.
- Actual file sizes.
- Allocated storage capacity.
- Internal fragmentation.
- Storage utilization.
- Correct aggregate statistics.

### FS-08 — Consistency Checker

Verify detection of:

- Invalid disk size.
- Invalid superblock.
- Invalid inode records.
- Invalid directory entries.
- Duplicate filenames.
- Invalid inode references.
- Shared data blocks.
- Orphan inodes.
- Orphan allocated blocks.
- Referenced blocks marked as free.
- Invalid file padding.

The consistency checker must remain read-only
and must not automatically repair disk images.

### FS-09 — File System Integration

Verify:

- Complete file operation workflows.
- Persistent storage across sessions.
- Storage inspection reports.
- Corruption reporting.
- Explicit formatting confirmation.
- Cancelled formatting.
- Main menu integration.
- Invalid operation recovery.

File system tests should use temporary disk images
rather than modify a user's persistent disk.

### Reference Storage Configuration

| Parameter | Expected value |
|---|---:|
| Total disk image size | 10,320 bytes |
| Data capacity | 8,192 bytes |
| Data block size | 64 bytes |
| Data block count | 128 |
| Maximum file size | 512 bytes |
| Maximum files | 16 |

The detailed binary layout is defined in
[FILESYSTEM_SPEC.md](../specifications/FILESYSTEM_SPEC.md).

---

## 9. Terminal Interface Tests

### UI-01 — Main Menu

Verify:

- Application branding.
- All 13 laboratory options.
- Correct menu navigation.
- Exit option.
- Invalid option handling.
- Return from specialized laboratories.

### UI-02 — Visual Components

Verify:

- Terminal theme.
- Reusable panels.
- Performance metric cards.
- Navigation elements.
- Input prompts.
- Status messages.
- Error and warning feedback.

### UI-03 — Responsive Layout

Verify rendering at representative terminal widths:

```text
48, 63, 64, 72, 104, 112, and 140 columns
```

Validation objectives:

- Readable content.
- Correct layout transitions.
- No unexpected horizontal overflow.
- Correct maximum dashboard width.
- Appropriate narrow-terminal presentation.
- Plain-text fallback when visual rendering is unsupported.

### UI-04 — Report Consistency

Verify:

- Accurate numerical values.
- Correct report headings.
- Correct algorithm identifiers.
- Valid execution timelines.
- Consistent visualization of memory states.
- Correct storage statistics.
- No unintended mutation of simulation results.

---

## 10. Application Integration Tests

### INT-01 — Command-Line Demonstrations

The consolidated CLI must support:

```bash
python code/main.py --demo-fcfs
python code/main.py --demo-sjf
python code/main.py --demo-rr --quantum 3
python code/main.py --demo-priority
python code/main.py --compare-all --quantum 2
python code/main.py --help
```

Expected behavior:

- Successful execution.
- Correct report generation.
- Exit status zero.
- No unhandled exceptions.
- No interactive menu for direct demonstrations.

The `--compare-all` option must execute all four
CPU scheduling algorithms.

### INT-02 — CLI Argument Validation

Verify rejection of:

- Non-positive quantum values.
- Non-integer quantum values.
- Quantum without a compatible demonstration.
- Conflicting demonstration flags.
- Unsupported command-line arguments.
- The retired `--compare-fcfs-sjf` option.

Invalid command-line arguments must return
a nonzero exit status.

### INT-03 — Session Isolation

Verify independent sessions for:

- CPU scheduling.
- Contiguous memory allocation.
- Paging.
- Page replacement.
- Virtual memory.
- TLB simulation.
- Effective Access Time.

Temporary simulation state must not unexpectedly
persist between independent laboratory sessions.

The file system is intentionally persistent.

### INT-04 — Input Robustness

Verify:

- Empty input handling.
- Invalid input recovery.
- EOF handling.
- Keyboard interruption handling.
- Graceful application termination.

### INT-05 — Repeated Navigation

Verify:

- Repeated entry into simulation laboratories.
- Repeated return to the main menu.
- Recovery from invalid selections.
- Deterministic simulation results.
- Absence of unhandled exceptions.
- Successful termination after repeated sessions.

---

## 11. Test Execution Commands

Run all commands from the project root with
the virtual environment activated.

### Complete Regression Suite

```bash
python -B -m pytest -q -p no:cacheprovider --tb=short
```

### Detailed Test Results

```bash
python -B -m pytest -v -p no:cacheprovider --durations=10
```

### Stop at First Failure

```bash
python -B -m pytest -x -v -p no:cacheprovider
```

### Test CPU Scheduling

```bash
python -B -m pytest tests/scheduling/ -q -p no:cacheprovider
```

### Test Memory Management

```bash
python -B -m pytest tests/memory/ -q -p no:cacheprovider
```

### Test File System

```bash
python -B -m pytest tests/filesystem/ -q -p no:cacheprovider
```

### Test Application Integration

```bash
python -B -m pytest tests/integration/ -q -p no:cacheprovider
```

### Test Core Interface

```bash
python -B -m pytest tests/core/ -q -p no:cacheprovider
```

### Test Unified CPU Comparison

```bash
python -B -m pytest \
    tests/scheduling/reports/test_comparison_four.py \
    tests/integration/scheduling/test_comparison_cli.py \
    -q -p no:cacheprovider
```

---

## 12. Static Code Analysis

Ruff is used to detect source code quality problems.

### Linting

```bash
python -m ruff check code/ tests/
```

### Formatting Verification

```bash
python -m ruff format --check code/ tests/
```

### Unused Imports and Variables

```bash
python -m ruff check code/ tests/ --select F401,F811,F841
```

### Undefined References

```bash
python -m ruff check code/ tests/ --select F821,F822,F823
```

Detected issues must be reviewed and resolved
before final release.

Formatting changes must not modify application behavior.

---

## 13. Code Coverage

Code coverage is used to identify code that has
not been exercised by automated tests.

With Coverage.py installed, execute:

```bash
python -B -m coverage erase

python -B -m coverage run --branch --source=code \
    -m pytest -q -p no:cacheprovider

python -B -m coverage report -m
```

Optional HTML coverage report:

```bash
python -B -m coverage html
```

### Suggested Coverage Objectives

| Component | Target |
|---|---:|
| Core simulation engines | At least 95% |
| Reports and visual components | At least 85% |
| Interactive menu controllers | At least 80% |

These values are internal quality objectives,
not official academic requirements.

Coverage percentages must not be treated as
proof of algorithm correctness.

Tests must also verify meaningful behavior,
boundary conditions, and mathematical invariants.

CLI tests executed through subprocesses may require
additional coverage configuration to measure
their child-process execution accurately.

---

## 14. Historical Validation Results

Previously recorded project milestones include:

| Development milestone | Tests passed |
|---|---:|
| Project foundation | 1 |
| Process and scheduling models | 37 |
| FCFS implementation | 46 |
| Gantt visualization | 61 |
| Process results table | 66 |
| FCFS technical audit | 78 |
| SJF integration | 124 |
| Round Robin | 173 |
| Priority Scheduling | 208 |
| CPU scheduling integration | 242 |
| Contiguous memory allocation | 300 |
| Virtual memory | 450 |
| TLB integration | 518 |
| Effective Access Time | 566 |
| CLI integration | 662 |
| Inode-based file system | 878 |

These figures represent historical regression milestones.

The detailed development history is maintained in
[DEVLOG.md](../development/DEVLOG.md).

They do not represent the current regression result
after source code refinement and consolidation.

---

## 15. Regression Policy

Regression testing is required after:

- Algorithm modifications.
- Data model modifications.
- Module renaming or relocation.
- Source file removal.
- Module consolidation.
- Import changes.
- User interface modifications.
- Dependency updates.
- Test suite consolidation.

When retiring functionality:

1. Identify all source and test dependencies.
2. Preserve relevant validation scenarios.
3. Adapt dependent modules and tests.
4. Remove obsolete functionality.
5. Verify test discovery.
6. Execute targeted regression tests.
7. Execute the complete regression suite.
8. Update technical documentation.

A reduced number of files must not result in
the loss of essential validation coverage.

---

## 16. Final Validation Record

**Current milestone:** V10 — Architecture Consolidation

**Validation status:** Pending final regression.

| Validation item | Result |
|---|---|
| Complete test discovery | Pending |
| CPU scheduling tests | Pending |
| Memory management tests | Pending |
| File system tests | Pending |
| Terminal interface tests | Pending |
| Integration tests | Pending |
| Unified comparison tests | Pending |
| Static analysis | Pending |
| Formatting verification | Pending |
| Code coverage | Pending |
| Fresh installation verification | Pending |

### Final Regression Summary

| Metric | Result |
|---|---|
| Total collected tests | Pending |
| Passed tests | Pending |
| Failed tests | Pending |
| Skipped tests | Pending |
| Execution time | Pending |
| Overall coverage | Pending |
| Validation date | Pending |
| Git commit | Pending |

This record must be updated using actual results
from the final project version.

---

## 17. Release Acceptance Criteria

ESINOS is considered ready for final submission when:

- All required tests are discovered successfully.
- All retained automated tests pass.
- No unresolved imports remain.
- All four scheduling algorithms produce valid results.
- The unified CPU comparison is operational.
- Memory management simulations remain consistent.
- TLB mappings remain coherent.
- Effective Access Time calculations are correct.
- File system operations preserve data integrity.
- Invalid inputs are handled safely.
- Interactive sessions remain isolated.
- Terminal layouts remain readable.
- CLI demonstrations execute correctly.
- Static analysis issues are resolved.
- Dependencies are correctly declared.
- Installation succeeds from a fresh clone.
- Technical documentation matches the implementation.
- Final validation results are recorded.

Successful historical tests do not replace
final regression testing.

---

## 18. Related Documentation

- [Project Specification](../specifications/SPEC.md)
- [File System Specification](../specifications/FILESYSTEM_SPEC.md)
- [Development Log](../development/DEVLOG.md)
- [Project README](../../README.md)

---

*ESINOS — Educational Operating System Simulator*
