
# ESINOS — Project Specification

> Educational Operating System Simulator  
> Functional requirements, technical architecture,
> simulation conventions, and project scope.

---

## 1. Project Overview

### Project Name

ESINOS — Educational Operating System Simulator

### Description

ESINOS is an educational operating system simulator
developed in Python.

The application reproduces fundamental operating system
mechanisms through deterministic simulations, interactive
laboratories, performance analysis, and terminal
visualizations.

ESINOS operates entirely in user space without modifying
the Linux kernel or interfering with the host operating
system's resource management.

### Educational Objectives

- Understand fundamental operating system mechanisms.
- Understand CPU scheduling algorithms.
- Analyze scheduling performance.
- Understand memory allocation strategies.
- Understand paging and address translation.
- Compare page replacement algorithms.
- Understand virtual memory and demand paging.
- Understand TLB behavior and performance.
- Calculate Effective Access Time.
- Understand inode-based file system organization.
- Connect theoretical concepts with practical implementation.

---

## 2. Academic Requirements

### 2.1 CPU Scheduling

Required functionality:

- First Come, First Served (FCFS).
- Shortest Job First (SJF).
- Round Robin (RR).
- Priority Scheduling.
- Gantt chart generation.
- Average waiting time calculation.
- Average turnaround time calculation.

### 2.2 Memory Management

Required functionality:

- Paging.
- Logical-to-physical address translation.
- FIFO page replacement.
- LRU page replacement.
- Optimal page replacement.
- Translation Lookaside Buffer (TLB).
- Effective Access Time (EAT).

### 2.3 Optional File System

Optional functionality:

- Inode-based indexed allocation.
- Virtual disk stored in a binary file.
- File creation.
- File reading.
- File deletion.

The optional file system is included in the implemented
scope of ESINOS.

### 2.4 Application Integration

- Unified interactive application menu.
- Accessible simulation laboratories.
- Integration of the implemented operating system modules.

---

## 3. Technical Environment

| Component | Selection |
|---|---|
| Programming language | Python 3.14 |
| Development environment | Ubuntu / WSL |
| Host operating system | Windows 11 |
| Source code editor | Visual Studio Code |
| Architecture | Modular |
| Terminal rendering | Rich |
| Testing framework | pytest |
| Static analysis | Ruff |
| Version control | Git |
| Repository hosting | GitHub |
| Development methodology | Incremental |
| Project organization | Individual |

Python virtual environments are used to isolate project
dependencies.

Runtime dependencies are declared in `requirements.txt`.

Development and testing dependencies are declared in
`requirements-dev.txt`.

---

## 4. System Architecture

ESINOS follows a modular architecture that separates
simulation logic from user interaction and presentation.

### Architectural Layers

```text
ESINOS Application
        |
        v
Application Controller
        |
        v
Terminal User Interface
        |
        +-------------------+-------------------+
        |                   |                   |
        v                   v                   v
 CPU Scheduling      Memory Management      File System
     Engine               Engine               Engine
        |                   |                   |
        v                   v                   v
 Scheduling Models    Memory Models       Storage Metadata
 and Algorithms       and Algorithms      and Persistence
```

### Architectural Principles

- Separation of concerns.
- Explicit module responsibilities.
- Reusable components.
- Deterministic simulation behavior.
- Independent simulation engines.
- Separation of computation and presentation.
- Validated input parameters.
- Testable implementation.
- Maintainable source code.

Core simulation modules must not depend on terminal
presentation modules.

### Project Organization

```text
ESINOS/
├── code/
│   ├── main.py
│   └── esinos/
│       ├── scheduling/
│       ├── memory/
│       ├── filesystem/
│       └── ui/
├── tests/
├── docs/
├── README.md
├── pyproject.toml
├── requirements.txt
└── requirements-dev.txt
```

Generated files, virtual environments, Python caches,
and runtime disk images are excluded from version control.

---

## 5. CPU Scheduling

### 5.1 Supported Algorithms

| Algorithm | Scheduling type | Selection policy |
|---|---|---|
| FCFS | Non-preemptive | Earliest arrival |
| SJF | Non-preemptive | Shortest available CPU burst |
| RR | Preemptive | FIFO queue with time quantum |
| Priority | Non-preemptive | Highest available priority |

### 5.2 Process Model

Each simulated process contains:

- Process identifier (PID).
- Arrival time.
- CPU burst time.
- Priority.

Process attributes are validated before simulation.

### 5.3 Simulation Conventions

- Single simulated CPU.
- Integer simulation time units.
- Non-negative arrival times.
- Strictly positive CPU burst times.
- Strictly positive priority values.
- Strictly positive Round Robin quantum.
- Lower numerical priority means higher scheduling priority.
- Zero context-switching overhead.
- No real process execution.
- No real CPU resource allocation.

Deterministic tie-breaking rules are applied when several
processes satisfy the same scheduling selection criteria.

For Round Robin, processes arriving at a quantum boundary
enter the ready queue before the preempted process is
requeued.

### 5.4 Performance Metrics

The simulation calculates:

| Metric | Definition |
|---|---|
| Arrival Time (AT) | Time at which the process becomes available |
| Burst Time (BT) | Required CPU execution time |
| Start Time (ST) | First CPU execution time |
| Completion Time (CT) | Final execution completion time |
| Waiting Time (WT) | Total time spent waiting |
| Turnaround Time (TAT) | Time from arrival to completion |
| Response Time (RT) | Time from arrival to first execution |

The fundamental metric equations are:

```text
Turnaround Time = Completion Time - Arrival Time

Waiting Time = Turnaround Time - Burst Time

Response Time = Start Time - Arrival Time

CPU Utilization = (CPU Busy Time / Makespan) × 100
```

The application also calculates:

- Average waiting time.
- Average turnaround time.
- Average response time.
- CPU busy time.
- CPU idle time.
- Total makespan.
- CPU utilization.

### 5.5 Scheduling Visualization

The application supports:

- Process configuration tables.
- Process execution results.
- Gantt charts.
- CPU idle interval visualization.
- Performance summaries.
- CPU activity visualization.

### 5.6 Unified Scheduling Comparison

The target architecture uses one unified comparison module:

`comparison_four.py`

The comparison includes:

- FCFS.
- SJF.
- Round Robin.
- Priority Scheduling.

Every algorithm receives an identical process workload.

The comparison reports execution timelines, performance
metrics, and the best-performing algorithms.

Equal performance values must be handled without
arbitrarily selecting a single winner.

The historical two-way and three-way comparison modules
are being retired during architecture consolidation.

### 5.7 Custom Scheduling

Users can configure their own process workloads and
execute individual scheduling algorithms or compare
all four algorithms.

---

## 6. Memory Management

The memory management subsystem contains six
complementary simulation laboratories.

### 6.1 Contiguous Memory Allocation

Supported allocation strategies:

- First Fit.
- Best Fit.
- Worst Fit.

Supported functionality:

- Memory allocation.
- Memory release.
- Free-block management.
- Adjacent free-block coalescing.
- Used and available memory statistics.
- External fragmentation calculation.
- Physical memory map visualization.

### 6.2 Paging and Address Translation

The paging simulator represents logical memory as pages
and physical memory as frames.

Supported functionality:

- Configurable page size.
- Configurable number of logical pages.
- Configurable number of physical frames.
- Page table management.
- Page mapping.
- Page unmapping.
- Address decomposition.
- Logical-to-physical address translation.
- Page fault detection.

Address translation follows:

```text
Page Number = Logical Address // Page Size

Offset = Logical Address % Page Size

Physical Address = Frame Number × Page Size + Offset
```

The offset remains unchanged during address translation.

An unmapped page produces a page fault.

### 6.3 Page Replacement

Supported algorithms:

| Algorithm | Replacement policy |
|---|---|
| FIFO | Oldest loaded page |
| LRU | Least recently accessed page |
| OPT | Page whose next use is farthest in the future |

Supported functionality:

- Configurable page reference sequence.
- Configurable frame capacity.
- Page hit detection.
- Page fault detection.
- Page eviction tracking.
- Frame evolution.
- Hit and fault rate calculation.
- Replacement algorithm comparison.
- Frame capacity analysis.
- Belady's anomaly detection.

OPT uses future reference knowledge and is therefore
an offline theoretical benchmark rather than a
practical online replacement policy.

### 6.4 Virtual Memory

The virtual memory simulator integrates address translation
with automatic page loading and replacement.

Supported functionality:

- Demand paging.
- Automatic page fault handling.
- FIFO and LRU online replacement.
- Offline OPT simulation.
- Physical frame allocation.
- Automatic page table updates.
- Logical-to-physical address translation.
- Memory access statistics.

Page replacement must preserve consistency between
the page table and physical memory frames.

### 6.5 Translation Lookaside Buffer

The TLB simulates a limited-capacity cache of
page-to-frame mappings.

Supported functionality:

- Configurable TLB capacity.
- FIFO replacement.
- LRU replacement.
- Mapping lookup.
- Mapping insertion.
- Mapping invalidation.
- TLB hit and miss tracking.
- TLB eviction tracking.
- TLB policy comparison.
- Virtual memory integration.

RAM replacement and TLB replacement are independently
configurable within the supported simulation modes.

When a physical frame is reused, obsolete TLB mappings
must be invalidated to prevent incorrect translations.

### 6.6 Effective Access Time

The EAT laboratory evaluates theoretical and simulated
memory access performance.

Supported functionality:

- Configurable memory access latency.
- Configurable TLB lookup latency.
- TLB hit rate.
- Page fault rate.
- Additional page fault penalty.
- Access time without a TLB.
- Access time with a TLB.
- FIFO and LRU TLB performance comparison.
- Saved time calculation.
- Latency reduction calculation.
- Speedup calculation.
- Break-even analysis.

The latency model represents a simplified educational
memory hierarchy rather than real hardware timing.

---

## 7. Inode-Based File System

ESINOS includes a persistent educational file system
implemented using a binary virtual disk.

### 7.1 Technical Configuration

| Parameter | Value |
|---|---|
| File system magic | ESINOSFS |
| Format version | 1 |
| Binary encoding | Little-endian |
| Disk image size | 10,320 bytes |
| Data capacity | 8,192 bytes |
| Block size | 64 bytes |
| Data blocks | 128 |
| Inodes | 16 |
| Direct pointers per inode | 8 |
| Maximum file size | 512 bytes |
| Maximum files | 16 |
| Maximum filename length | 48 UTF-8 bytes |
| Default disk image | esinos.disk |

### 7.2 Supported Operations

- Create files.
- Read files.
- Replace file contents.
- Delete files.
- List files.
- Display inode table.
- Display allocation bitmap.
- Display disk map.
- Display storage statistics.
- Check file system consistency.
- Format the disk with explicit confirmation.
- Reopen existing disk images.

### 7.3 Storage Requirements

- Persistent file contents.
- Indexed allocation using direct inode pointers.
- Unique block ownership.
- Consistent allocation bitmap.
- Valid directory and inode references.
- Safe handling of failed operations.
- Protection against automatic replacement of invalid images.

The detailed storage architecture is documented in
[FILESYSTEM_SPEC.md](FILESYSTEM_SPEC.md).

---

## 8. Terminal User Interface

The application provides an interactive terminal interface
using Rich with a plain-text fallback.

### 8.1 Main Menu

| Option | Laboratory |
|---:|---|
| 1 | FCFS Scheduling |
| 2 | SJF Scheduling |
| 3 | Round Robin Scheduling |
| 4 | Priority Scheduling |
| 5 | Compare All Algorithms |
| 6 | Custom CPU Scheduling |
| 7 | Memory Management |
| 8 | Paging and Address Translation |
| 9 | Page Replacement |
| 10 | Virtual Memory |
| 11 | TLB Management |
| 12 | Effective Access Time |
| 13 | Inode-Based File System |
| 0 | Exit |

### 8.2 Interface Requirements

- Unified visual identity.
- Clear menu organization.
- Consistent input prompts.
- Consistent feedback messages.
- Readable performance reports.
- Responsive terminal layouts.
- Accessible text-based presentation.
- Graceful input interruption handling.
- Recovery from invalid inputs.
- Independent simulation sessions.

### 8.3 Visualization Features

- CPU scheduling dashboards.
- Execution timelines.
- Gantt charts.
- Memory allocation maps.
- Page table visualization.
- Physical frame visualization.
- Page replacement history.
- TLB cache visualization.
- EAT performance reports.
- Inode and storage visualization.

### 8.4 Interactive Step Explorer

The Step Explorer provides step-by-step inspection
of supported memory simulations.

It allows users to inspect simulation states,
navigate execution steps, and analyze memory
access events.

Supported simulation categories include:

- Page replacement.
- Virtual memory.
- TLB-integrated virtual memory.

### 8.5 Command-Line Interface

The consolidated CLI targets the following commands:

```bash
python code/main.py

python code/main.py --demo-fcfs

python code/main.py --demo-sjf

python code/main.py --demo-rr --quantum 3

python code/main.py --demo-priority

python code/main.py --compare-all --quantum 2

python code/main.py --help
```

The default Round Robin demonstration quantum is 3.

The default comparison quantum is 2.

The `--compare-all` command compares all four
scheduling algorithms in the consolidated architecture.

The historical `--compare-fcfs-sjf` command is removed
as part of the V10 consolidation.

Final CLI compatibility must be confirmed through
regression testing.

---

## 9. Non-Functional Requirements

### 9.1 Correctness

- Scheduling algorithms must produce consistent results.
- Performance metrics must follow their defined equations.
- Memory mappings must remain valid.
- File system structures must remain consistent.
- Invalid configurations must be rejected.

### 9.2 Reliability

- Invalid user input must not terminate normal operation.
- Simulation sessions must remain isolated.
- EOF and keyboard interruptions must be handled gracefully.
- File system operations must preserve structural integrity.

### 9.3 Maintainability

- Source files must have clearly defined responsibilities.
- Functions and classes must have meaningful names.
- Non-trivial implementation logic must be documented.
- Unnecessary duplication should be avoided.
- Obsolete functionality must be removed with its dependencies.

### 9.4 Testability

- Simulation engines must be independently testable.
- Tests must produce reproducible results.
- Randomized audits must use deterministic seeds.
- Integration tests must verify interactions between modules.
- Regression testing must follow significant code changes.

### 9.5 Portability

- The application must run within the supported Python
  development environment.
- Dependencies must be declared explicitly.
- Installation must be reproducible from the repository.
- Interactive terminal capabilities must not be mandatory
  for plain-text execution.

---

## 10. Validation Strategy

ESINOS uses complementary validation approaches:

- Unit testing.
- Integration testing.
- End-to-end CLI testing.
- Boundary testing.
- Invalid input testing.
- Randomized algorithm auditing.
- Mathematical verification.
- Binary serialization testing.
- Persistence testing.
- Corruption detection testing.
- Responsive layout testing.
- Regression testing.
- Static code analysis.
- Code coverage analysis.

Detailed testing objectives are maintained in
[TEST_PLAN.md](../testing/TEST_PLAN.md).

Historical validation results are maintained in
[DEVLOG.md](../development/DEVLOG.md).

A new verified baseline must be established after
the latest architecture consolidation.

---

## 11. Simulation Limitations

ESINOS intentionally simplifies real operating system
mechanisms for educational purposes.

### CPU Scheduling

- Single simulated CPU.
- No multicore scheduling.
- No actual process execution.
- No context-switching overhead.
- No dynamic process priority adjustment.
- No implementation of a real kernel scheduler.

### Memory Management

- Simplified memory hierarchy.
- Fixed memory configuration within each simulation.
- No real RAM allocation by the simulator's memory manager.
- No hardware-level MMU emulation.
- No actual operating system swapping.
- OPT requires future reference information.

### File System

- Fixed disk geometry.
- Flat root directory.
- Regular files only.
- Limited file count and file size.
- Direct inode pointers only.
- No permissions or ownership.
- No hard links or symbolic links.
- No journaling.
- No concurrent access support.
- No automatic corruption repair.
- No guaranteed power-loss durability.

### General Scope

ESINOS is not a bootable operating system.

It is not a kernel, hypervisor, hardware emulator,
or replacement for the host operating system.

---

## 12. Project Deliverables

| Deliverable | Description |
|---|---|
| `code/` | Documented Python source code |
| `tests/` | Automated validation suite |
| `docs/` | Technical documentation |
| `README.md` | Installation and usage instructions |
| `report.pdf` | Academic project report |
| `demo.mp4` | Project demonstration video |
| GitHub repository | Version-controlled project distribution |

The academic report must explain the project approach,
architecture, implementation challenges, results,
and connections to operating system concepts.

The demonstration video must present the implemented
functionality and explain relevant source code.

---

## 13. Implementation Status

| Subsystem | Implementation status |
|---|---|
| Project foundation | Implemented |
| CPU scheduling | Implemented |
| Custom CPU scheduling | Implemented |
| Four-way scheduling comparison | Implemented |
| Contiguous memory allocation | Implemented |
| Paging and address translation | Implemented |
| Page replacement | Implemented |
| Virtual memory | Implemented |
| TLB simulation | Implemented |
| Effective Access Time | Implemented |
| Inode-based file system | Implemented |
| Terminal user interface | Implemented |
| Step Explorer | Implemented |
| Architecture consolidation | In progress |
| Final regression validation | Pending |
| Academic delivery | Pending |

Implementation status does not establish successful
validation of the latest source code revision.

The development roadmap records remaining work in
[ROADMAP.md](../development/ROADMAP.md).

---

## 14. Acceptance Criteria

The final version of ESINOS is ready for submission when:

- All required simulation mechanisms are operational.
- All four scheduling algorithms are accessible.
- The consolidated scheduling comparison is operational.
- All memory management laboratories are accessible.
- File system operations preserve storage consistency.
- The application handles invalid inputs appropriately.
- The complete regression suite passes.
- No unresolved source code dependencies remain.
- Installation succeeds from a fresh repository clone.
- Technical documentation matches the implementation.
- The README provides reproducible usage instructions.
- The academic report and demonstration video are complete.

---

*ESINOS — Educational Operating System Simulator*
