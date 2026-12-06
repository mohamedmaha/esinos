
# ESINOS — Development Log

> Educational Operating System Simulator  
> Development history, technical milestones, and quality assurance.

---

## 1. Project Foundation

**Status:** Validated

### Development

- Initialized the ESINOS project.
- Selected Python as the implementation language.
- Configured Ubuntu through Windows Subsystem for Linux (WSL).
- Established a modular project architecture.
- Configured Git, GitHub, pytest, and the virtual environment.

### Technical Challenge

Virtual environment creation initially failed because `ensurepip` was unavailable.

The issue was resolved by installing `python3.14-venv` and recreating the virtual environment.

### Initial Environment

| Component | Configuration |
|---|---|
| Operating environment | Ubuntu / WSL |
| Python | 3.14.4 |
| Testing framework | pytest 9.2.0 |
| Version control | Git and GitHub |

**Historical validation:** 1 automated test passed.

---

## 2. CPU Scheduling

### Phase 1 — FCFS Scheduling

**Status:** Historically validated

Implemented:

- Immutable process and scheduling result models.
- First Come First Served scheduling.
- Stable arrival-time ordering.
- CPU idle interval management.
- Scheduling performance metrics.
- Gantt chart visualization.
- Process results tables.
- Command-line demonstrations.

Validation included 100 reproducible scheduling scenarios covering execution order, timing calculations, CPU activity, and non-preemptive behavior.

**Regression baseline:** 78 tests passed.

### Phase 2 — SJF Scheduling

**Status:** Historically validated

Implemented:

- Non-preemptive Shortest Job First scheduling.
- Ready-process selection.
- Deterministic tie-breaking.
- CPU idle interval handling.
- Scheduling reports and CLI integration.

Validation included randomized scheduling scenarios, simultaneous arrivals, tie-breaking, and large arrival-time values.

**Regression baseline:** 124 tests passed.

### Phase 3 — Round Robin Scheduling

**Status:** Historically validated

Implemented:

- Preemptive Round Robin scheduling.
- Configurable positive integer quantum.
- FIFO ready queue.
- Remaining CPU burst tracking.
- Multiple execution intervals per process.
- Response and completion time tracking.
- Arrival handling at quantum boundaries.

The simulation assumes zero context-switch overhead. Processes arriving at a quantum boundary enter the ready queue before the preempted process is requeued.

**Regression baseline:** 173 tests passed.

### Phase 4 — Priority Scheduling

**Status:** Historically validated

Implemented:

- Non-preemptive Priority Scheduling.
- Lower numerical value representing higher priority.
- Deterministic process selection.
- Stable tie-breaking.
- Scheduling report and CLI integration.

Validation included 100 randomized priority scenarios and 40 randomized FCFS equivalence scenarios.

**Regression baseline:** 208 tests passed.

### CPU Scheduling — Integration Milestone

The four scheduling algorithms were integrated into a unified CPU scheduling laboratory.

Additional features included:

- Custom process configuration.
- Four-algorithm performance comparison.
- Waiting, turnaround, and response time metrics.
- CPU utilization and idle-time statistics.
- Gantt chart rendering.

**Regression baseline:** 242 tests passed.

---

## 3. Memory Management

### Phase 5A — Contiguous Memory Allocation

**Status:** Historically validated

Implemented:

- Memory block representation.
- First Fit allocation.
- Best Fit allocation.
- Worst Fit allocation.
- Memory allocation and release.
- Adjacent free-block coalescing.
- External fragmentation analysis.
- Physical memory visualization.

**Regression baseline:** 300 tests passed.

### Paging and Address Translation

Implemented:

- Logical and physical memory representation.
- Page table management.
- Page-to-frame mapping.
- Logical-to-physical address translation.
- Page fault detection.
- Interactive paging laboratory.

### Page Replacement

Implemented:

- First In, First Out (FIFO).
- Least Recently Used (LRU).
- Optimal Page Replacement (OPT).
- Page hit and fault statistics.
- Frame capacity analysis.
- Belady's anomaly detection.
- Replacement policy comparison.

### Phase 5I — Virtual Memory

**Status:** Historically validated

Implemented:

- Demand paging.
- Automatic page fault handling.
- FIFO and LRU online replacement.
- Offline OPT simulation.
- Automatic page table updates.
- Physical frame management.
- Virtual memory reports.

Validation:

- 180 randomized simulations.
- 7,200 randomized memory accesses.
- Page table and frame consistency checks.
- Address translation verification.
- Simulation determinism and isolation.

**Regression baseline:** 450 tests passed.

### Phase 5J — Translation Lookaside Buffer

**Status:** Historically validated

Implemented:

- Configurable TLB capacity.
- FIFO and LRU cache replacement.
- TLB lookup and insertion.
- Automatic mapping invalidation.
- Independent RAM and TLB replacement policies.
- Direct translation on TLB hits.
- TLB statistics and policy comparison.

Validation:

- 68 TLB-specific test cases.
- 200 randomized integration simulations.
- 10,000 randomized memory accesses.

**Regression baseline:** 518 tests passed.

### Phase 5K — Effective Access Time

**Status:** Historically validated

Implemented:

- Classical Effective Access Time model.
- Page fault penalty integration.
- Simulation-based probability extraction.
- No-TLB, FIFO TLB, and LRU TLB comparison.
- Latency reduction and speedup calculations.
- Break-even and slowdown analysis.

Validation:

- 48 EAT-specific test cases.
- 200 randomized integration simulations.
- 8,000 audited memory accesses.
- 500 randomized mathematical configurations.

**Regression baseline:** 566 tests passed.

---

## 4. Phase 6 — Application Integration

**Date:** 2026-12-04  
**Status:** Historically validated

Integrated the CPU scheduling and memory management modules into a unified interactive application.

### Quality Assurance

- End-of-file robustness.
- Session isolation.
- Command-line argument validation.
- Command-line demonstration integration.
- Invalid input recovery.
- Repeated navigation testing.

### Stress Testing

- 40 consecutive laboratory sessions.
- 80 invalid inputs.
- 281 scripted input entries.
- Deterministic EAT results.
- Successful recovery from invalid inputs.

**Regression baseline:** 662 tests passed.

---

## 5. Phase 7 — Inode-Based File System

**Status:** Historically validated

Implemented an educational persistent file system based on a fixed-size binary virtual disk.

### Features

- Superblock and versioned disk layout.
- Block allocation bitmap.
- Inode allocation and direct block pointers.
- Flat root directory.
- File creation, reading, writing, and deletion.
- Non-contiguous block allocation.
- Persistent storage.
- Atomic disk image publication and replacement.
- Storage statistics.
- Read-only file system consistency checking.
- Interactive file system laboratory.

### Validation

| Validation category | Recorded result |
|---|---:|
| File system tests | 216 |
| Randomized operations | 2,000 |
| Exhaustive file-size cases | 513 |
| Targeted corruption scenarios | 8 |

Additional validation included binary image verification, persistence fault injection, and application integration tests.

**Regression baseline:** 878 tests passed, 0 failures.

### Known Limitations

- Fixed disk geometry.
- Flat root directory.
- Maximum file size of 512 bytes.
- Maximum of 16 files.
- No concurrent access support.
- No journaling.
- No automatic corruption repair.
- No guaranteed power-loss durability.

---

## 6. Terminal User Experience

**Status:** Implemented; final regression pending.

The terminal interface was progressively enhanced using Rich.

### Features

- Unified application branding.
- Visual main menu.
- Scheduling dashboards.
- CPU execution timelines.
- Memory and paging visualization.
- TLB and EAT reports.
- Inode and disk storage visualization.
- Interactive simulation step explorer.
- Responsive terminal layouts.
- Unified input prompts and feedback.
- Plain-text fallback for non-interactive terminals.

Presentation logic remains separated from simulation engines.

---

## 7. V9 — Source Code Refinement

**Status:** Final verification pending.

### Objectives

- Improve source code readability.
- Standardize naming and formatting.
- Improve technical documentation.
- Clarify module responsibilities.
- Reduce unnecessary duplication.
- Preserve algorithm correctness.
- Maintain separation between simulation and presentation.

The refinement covers the scheduling, memory management,
file system, and terminal interface modules.

Final regression testing is required to validate the revised implementation.

---

## 8. V10 — Architecture Consolidation

**Date:** 2026-12-06  
**Status:** In progress.

### Generated Files Cleanup

Removed generated Python bytecode caches and development
caches from the working project structure.

The generated virtual disk was also removed from the
visible project tree.

| Metric | Before | After |
|---|---:|---:|
| Visible files | 597 | 234 |
| Visible directories | 108 | 57 |

The `.gitignore` configuration excludes generated files,
virtual environments, virtual disks, and development caches.

### CPU Comparison Consolidation

The architecture is being simplified to maintain a single
four-algorithm scheduling comparison.

Retained algorithms:

- FCFS.
- SJF.
- Round Robin.
- Priority Scheduling.

The consolidation targets the removal of the historical
two-way and three-way comparison modules.

### CLI Changes

- Remove the historical `--compare-fcfs-sjf` option.
- Update `--compare-all` to compare all four algorithms.
- Preserve configurable Round Robin quantum.
- Preserve individual scheduling demonstrations.
- Preserve interactive and custom scheduling comparisons.

### Test Suite Adaptation

Relevant comparison tests are being consolidated.

The remaining CLI assertions referring to removed
functionality must be updated before final validation.

### Validation Status

A complete regression run is required after the
consolidation to establish a new verified baseline.

---

## 9. Historical Regression Milestones

The following results represent recorded development
milestones, not the current test suite status.

| Milestone | Tests passed |
|---|---:|
| Project foundation | 1 |
| Process models | 19 |
| Scheduling result models | 37 |
| FCFS implementation | 46 |
| Gantt visualization | 61 |
| Process results table | 66 |
| FCFS technical audit | 78 |
| SJF technical audit | 108 |
| SJF integration | 124 |
| Round Robin | 173 |
| Priority Scheduling | 208 |
| CPU scheduling integration | 242 |
| Contiguous memory allocation | 300 |
| Virtual memory | 450 |
| TLB | 518 |
| Effective Access Time | 566 |
| CLI integration | 662 |
| Inode-based file system | 878 |

---

## 10. Engineering Practices

Throughout development, the project has employed:

- Modular software architecture.
- Separation of simulation and presentation.
- Input validation.
- Deterministic algorithm behavior.
- Immutable data models where appropriate.
- Automated unit and integration testing.
- Reproducible randomized testing.
- Regression testing.
- Version control.
- Incremental development and technical audits.

---

## 11. Finalization

The remaining work includes:

- Complete architecture consolidation.
- Final source code review.
- Update remaining CLI tests.
- Execute the complete regression suite.
- Verify test coverage.
- Perform static code analysis.
- Finalize technical documentation.
- Update the project README.
- Prepare the academic report.
- Record the demonstration video.
- Prepare the oral defense.

Final validation results will be recorded after the
complete test suite has been executed successfully.

---

*ESINOS — Educational Operating System Simulator*
