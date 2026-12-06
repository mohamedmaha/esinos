
<div align="center">

# ESINOS

### Educational Operating System Simulator

**Explore. Simulate. Understand.**

An interactive, modular, and educational operating system
simulator built with Python.

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20WSL-E95420?logo=ubuntu&logoColor=white)
![Interface](https://img.shields.io/badge/Interface-Rich-22D3EE)
![Testing](https://img.shields.io/badge/Testing-pytest-0A9EDC?logo=pytest&logoColor=white)
![Architecture](https://img.shields.io/badge/Architecture-Modular-8B5CF6)
![Project](https://img.shields.io/badge/Project-Academic-14B8A6)

[Overview](#1-project-overview) ·
[Features](#2-key-features) ·
[Installation](#8-installation) ·
[Usage](#9-usage) ·
[Testing](#11-testing-and-quality-assurance) ·
[Documentation](#13-documentation)

</div>

---

## 1. Project Overview

**ESINOS** is an educational operating system simulator
designed to reproduce fundamental operating system
mechanisms through interactive simulations, performance
analysis, and terminal visualizations.

The project bridges theoretical operating system concepts
and practical software implementation.

It provides three major simulation engines:

- CPU Scheduling.
- Memory Management.
- Inode-Based File System.

All simulations operate entirely in user space without
modifying the host operating system or the Linux kernel.

ESINOS is not a bootable operating system. It is an
educational environment for studying, experimenting with,
and understanding operating system mechanisms.

---

## 2. Key Features

| Subsystem | Capabilities |
|---|---|
| CPU Scheduling | FCFS, SJF, Round Robin, Priority |
| Scheduling Analysis | Performance metrics, Gantt charts, four-way comparison |
| Memory Allocation | First Fit, Best Fit, Worst Fit |
| Paging | Page tables and address translation |
| Page Replacement | FIFO, LRU, OPT |
| Virtual Memory | Demand paging and automatic page replacement |
| TLB | FIFO and LRU cache policies |
| Performance Analysis | Effective Access Time and latency comparison |
| File System | Persistent virtual disk and inode-based allocation |
| Integrity Analysis | File system consistency checking |
| Visualization | Interactive terminal dashboards and reports |
| Step Explorer | Step-by-step memory simulation inspection |
| Quality Assurance | Automated tests and reproducible audits |

---

## 3. System Architecture

ESINOS follows a modular, layered architecture that
separates simulation logic from terminal presentation.

```mermaid
flowchart TD
    A["ESINOS Application"] --> B["Application Controller"]
    B --> C["Terminal User Interface"]

    C --> D["CPU Scheduling"]
    C --> E["Memory Management"]
    C --> F["File System"]

    D --> D1["Scheduling Algorithms"]
    D --> D2["Process Models"]
    D --> D3["Performance Analysis"]

    E --> E1["Memory Allocation"]
    E --> E2["Paging & Replacement"]
    E --> E3["Virtual Memory"]
    E --> E4["TLB & EAT"]

    F --> F1["Virtual Disk"]
    F --> F2["Inodes & Directory"]
    F --> F3["Storage Allocation"]
    F --> F4["Integrity & Persistence"]

    classDef cpu fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef memory fill:#F3E8FF,stroke:#9333EA,color:#581C87
    classDef storage fill:#CCFBF1,stroke:#0D9488,color:#134E4A

    class D,D1,D2,D3 cpu
    class E,E1,E2,E3,E4 memory
    class F,F1,F2,F3,F4 storage
```

### Architectural Principles

- Separation of concerns.
- Independent simulation engines.
- Reusable terminal components.
- Explicit module responsibilities.
- Deterministic algorithm behavior.
- Input validation.
- Immutable data models where appropriate.
- Reproducible automated testing.

---

## 4. CPU Scheduling

The CPU scheduling engine simulates process execution
on a single processor.

### 4.1 Supported Algorithms

| Algorithm | Type | Selection strategy |
|---|---|---|
| FCFS | Non-preemptive | Earliest arriving process |
| SJF | Non-preemptive | Shortest available CPU burst |
| Round Robin | Preemptive | FIFO ready queue with time quantum |
| Priority | Non-preemptive | Highest available priority |

Lower numerical priority values represent higher
scheduling priorities.

### 4.2 Performance Metrics

| Metric | Abbreviation | Description |
|---|---|---|
| Arrival Time | AT | Process arrival timestamp |
| Burst Time | BT | Required CPU execution time |
| Start Time | ST | First execution timestamp |
| Completion Time | CT | Final completion timestamp |
| Waiting Time | WT | Total waiting time |
| Turnaround Time | TAT | Time between arrival and completion |
| Response Time | RT | Time until first execution |

Additional statistics include:

- Average waiting time.
- Average turnaround time.
- Average response time.
- CPU utilization.
- CPU busy time.
- CPU idle time.
- Makespan.

### 4.3 Scheduling Comparison

The unified comparison laboratory executes all four
scheduling algorithms using an identical workload.

It provides:

- Comparative performance tables.
- Shared execution timelines.
- Gantt chart visualization.
- Best-performing algorithm identification.
- Equal-performance tie handling.
- Configurable Round Robin quantum.

The consolidated implementation is maintained in
`comparison_four.py`.

### 4.4 Custom Scheduling

Users can define their own processes by configuring:

- Arrival times.
- CPU burst times.
- Priority values.
- Round Robin quantum.

Custom workloads can be executed using an individual
algorithm or the complete four-way comparison.

### 4.5 Simulation Conventions

- Single simulated CPU.
- Integer simulation time units.
- Zero context-switching overhead.
- Deterministic tie-breaking.
- No actual operating system process execution.

---

## 5. Memory Management

The memory management engine provides six interactive
simulation laboratories.

### 5.1 Contiguous Memory Allocation

Supported strategies:

- First Fit.
- Best Fit.
- Worst Fit.

Features:

- Memory allocation and release.
- Free-block management.
- Adjacent free-block coalescing.
- External fragmentation analysis.
- Physical memory visualization.
- Memory utilization statistics.

### 5.2 Paging and Address Translation

Features:

- Configurable page size.
- Configurable logical pages and physical frames.
- Page table management.
- Page mapping and unmapping.
- Logical-to-physical address translation.
- Page fault detection.
- Physical memory visualization.

Address translation follows:

```text
Page Number = Logical Address // Page Size

Offset = Logical Address % Page Size

Physical Address = Frame Number × Page Size + Offset
```

### 5.3 Page Replacement

| Algorithm | Replacement policy |
|---|---|
| FIFO | First loaded page |
| LRU | Least recently used page |
| OPT | Page whose next use is farthest in the future |

Features:

- Page hit and fault tracking.
- Page eviction analysis.
- Physical frame evolution.
- Replacement algorithm comparison.
- Frame capacity analysis.
- Belady's anomaly detection.

OPT operates as an offline theoretical benchmark
using knowledge of future page references.

### 5.4 Virtual Memory

The virtual memory laboratory integrates paging
and page replacement.

Features:

- Demand paging.
- Automatic page fault handling.
- FIFO and LRU online replacement.
- Offline OPT simulation.
- Automatic page table updates.
- Physical frame management.
- Memory access statistics.

### 5.5 Translation Lookaside Buffer

The TLB laboratory simulates a limited-capacity
cache of page-to-frame mappings.

Features:

- Configurable TLB capacity.
- FIFO and LRU cache replacement.
- TLB hit and miss tracking.
- Mapping insertion and invalidation.
- Cache eviction statistics.
- Independent RAM and TLB replacement policies.
- Automatic invalidation of obsolete mappings.
- TLB policy comparison.

### 5.6 Effective Access Time

The EAT laboratory evaluates the performance of
a simplified memory hierarchy.

Features:

- Configurable memory access latency.
- Configurable TLB lookup latency.
- Configurable hit and fault rates.
- Page fault penalty modeling.
- Theoretical and simulation-based calculations.
- Latency reduction analysis.
- Speedup calculation.
- Break-even analysis.

---

## 6. Inode-Based File System

ESINOS includes a persistent educational file system
implemented using a binary virtual disk.

### 6.1 Storage Configuration

| Parameter | Value |
|---|---|
| File system magic | ESINOSFS |
| Format version | 1 |
| Binary encoding | Little-endian |
| Total disk size | 10,320 bytes |
| Data capacity | 8,192 bytes |
| Block size | 64 bytes |
| Data blocks | 128 |
| Inodes | 16 |
| Direct pointers per inode | 8 |
| Maximum file size | 512 bytes |
| Maximum file count | 16 |
| Maximum filename length | 48 UTF-8 bytes |

### 6.2 Disk Architecture

```text
┌──────────────────────────────────┐
│ Superblock            64 bytes  │
├──────────────────────────────────┤
│ Block Bitmap          16 bytes  │
├──────────────────────────────────┤
│ Inode Table        1,024 bytes  │
├──────────────────────────────────┤
│ Root Directory     1,024 bytes  │
├──────────────────────────────────┤
│ Data Area          8,192 bytes  │
│                                  │
│ 128 blocks × 64 bytes           │
└──────────────────────────────────┘

Total disk size: 10,320 bytes
```

### 6.3 Supported Operations

- Create files.
- Read files.
- Replace file contents.
- Delete files.
- List files.
- Display inode table.
- Display allocation bitmap.
- Visualize disk organization.
- Display storage statistics.
- Check file system consistency.
- Format the disk with explicit confirmation.

### 6.4 Persistence and Integrity

The default virtual disk is stored in:

```text
esinos.disk
```

The disk is created when needed and preserves file
contents across application sessions.

The persistence layer supports atomic disk image
publication and replacement.

The consistency checker performs read-only
inspection of storage structures.

Invalid disk images must not be automatically
overwritten.

> **Important:** Deleting `esinos.disk` removes the
> virtual file system data. Back up the disk image
> before deleting or formatting it.

For the complete storage specification, see
[File System Specification](docs/specifications/FILESYSTEM_SPEC.md).

---

## 7. Terminal User Experience

ESINOS uses Rich to provide a structured and
interactive terminal interface.

### Visualization Features

- Unified visual main menu.
- CPU scheduling dashboards.
- Gantt charts and execution timelines.
- Comparative performance tables.
- Physical memory maps.
- Page table visualization.
- Page replacement history.
- TLB cache visualization.
- Effective Access Time reports.
- Inode and disk storage visualization.
- Responsive terminal layouts.
- Consistent prompts and feedback messages.

### Interactive Step Explorer

The Step Explorer allows users to inspect supported
memory simulations one step at a time.

It supports:

- Previous and next step navigation.
- Direct step selection.
- Simulation trace inspection.
- Physical frame state inspection.
- TLB state inspection.
- Cumulative performance statistics.

Supported simulations include page replacement,
virtual memory, and TLB-integrated virtual memory.

### Plain-Text Compatibility

When visual terminal rendering is unsupported,
ESINOS provides a plain-text presentation.

---

## 8. Installation

### 8.1 Prerequisites

- Python 3.14 — project development environment.
- Git.
- Linux or Ubuntu through WSL.
- A terminal supporting Python execution.

### 8.2 Clone the Repository

Use the repository URL provided by GitHub's
**Code** menu to clone the project.

Then navigate to the cloned repository directory.

### 8.3 Create a Virtual Environment

Run the following commands from the project root:

```bash
python3 -m venv .venv
```

Activate the environment:

```bash
source .venv/bin/activate
```

If virtual environment creation fails because
`ensurepip` is unavailable, install the corresponding
Python virtual environment package.

For Python 3.14 on a compatible Ubuntu installation:

```bash
sudo apt install python3.14-venv
```

### 8.4 Install Runtime Dependencies

```bash
python -m pip install -r requirements.txt
```

### 8.5 Install Development Dependencies

To run the automated test suite:

```bash
python -m pip install -r requirements-dev.txt
```

Verify dependency consistency:

```bash
python -m pip check
```

---

## 9. Usage

### 9.1 Start the Application

```bash
python code/main.py
```

### 9.2 Interactive Main Menu

| Option | Laboratory |
|---:|---|
| 1 | FCFS Scheduling |
| 2 | SJF Scheduling |
| 3 | Round Robin Scheduling |
| 4 | Priority Scheduling |
| 5 | Compare All Algorithms |
| 6 | Custom CPU Scheduling |
| 7 | Memory Management |
| 8 | Paging & Address Translation |
| 9 | Page Replacement |
| 10 | Virtual Memory |
| 11 | TLB Management |
| 12 | Effective Access Time |
| 13 | Inode-Based File System |
| 0 | Exit |

Select a laboratory by entering its corresponding
option number.

### 9.3 Direct CPU Demonstrations

Run individual demonstrations without opening
the interactive main menu.

**FCFS**

```bash
python code/main.py --demo-fcfs
```

**SJF**

```bash
python code/main.py --demo-sjf
```

**Round Robin**

```bash
python code/main.py --demo-rr --quantum 3
```

**Priority Scheduling**

```bash
python code/main.py --demo-priority
```

### 9.4 Compare All Scheduling Algorithms

```bash
python code/main.py --compare-all --quantum 2
```

In the consolidated CLI, this command compares:

- FCFS.
- SJF.
- Round Robin.
- Priority Scheduling.

The default comparison quantum is 2.

The default individual Round Robin quantum is 3.

The quantum must be a positive integer.

### 9.5 Command Reference

| Argument | Description |
|---|---|
| `--demo-fcfs` | Run FCFS demonstration |
| `--demo-sjf` | Run SJF demonstration |
| `--demo-rr` | Run Round Robin demonstration |
| `--demo-priority` | Run Priority Scheduling demonstration |
| `--compare-all` | Compare all four scheduling algorithms |
| `--quantum N` | Set the Round Robin quantum |
| `--help` | Display available arguments |

Demonstration flags are mutually exclusive.

The quantum argument is supported by
`--demo-rr` and `--compare-all`.

Display the complete CLI reference:

```bash
python code/main.py --help
```

---

## 10. Simulation Examples

The following reference scenarios illustrate
expected simulation behavior.

### 10.1 CPU Scheduling

Consider the following workload:

| Process | Arrival Time | Burst Time |
|---|---:|---:|
| P1 | 0 | 5 |
| P2 | 1 | 3 |
| P3 | 2 | 1 |

#### FCFS Timeline

```text
|    P1    |   P2   | P3 |
0          5        8    9
```

#### SJF Timeline

```text
|    P1    | P3 |   P2   |
0          5    6        9
```

#### Round Robin Timeline

Quantum = 2

```text
| P1 | P2 | P3 | P1 | P2 | P1 |
0    2    4    5    7    8    9
```

Expected performance:

| Algorithm | Average WT | Average TAT | Average RT |
|---|---:|---:|---:|
| FCFS | 3.33 | 6.33 | 3.33 |
| SJF | 2.67 | 5.67 | 2.67 |
| Round Robin | 3.33 | 6.33 | 1.00 |

This reference workload illustrates three individual
scheduling algorithms. The application also supports
Priority Scheduling and a complete four-way comparison.

### 10.2 Logical-to-Physical Address Translation

```text
Page size:        128 bytes
Logical address:  275
Page number:      2
Offset:           19
Mapped frame:     3

Physical address = 3 × 128 + 19
Physical address = 403
```

### 10.3 Page Replacement

Reference sequence:

```text
7 0 1 2 0 3 0 4 2 3 0 3 2
```

Available frames: 3.

Expected results:

| Algorithm | Page Faults | Page Hits |
|---|---:|---:|
| FIFO | 10 | 3 |
| LRU | 9 | 4 |
| OPT | 7 | 6 |

### 10.4 Effective Access Time

Reference configuration:

```text
Memory access time: 100 ns
TLB lookup time:     10 ns
TLB hit rate:        80%
Page fault rate:      0%
```

Expected performance:

| Metric | Result |
|---|---:|
| EAT without TLB | 200 ns |
| EAT with TLB | 130 ns |
| Saved time | 70 ns |
| Latency reduction | 35% |

### 10.5 File System Allocation

A file containing 100 bytes requires two
64-byte data blocks.

```text
Actual file size:       100 bytes
Allocated capacity:     128 bytes
Allocated blocks:         2
Internal fragmentation:  28 bytes
```

---

## 11. Testing and Quality Assurance

ESINOS uses pytest to validate simulation correctness,
application integration, and storage integrity.

### 11.1 Testing Strategy

- Unit tests.
- Integration tests.
- End-to-end CLI tests.
- Boundary and invalid input tests.
- Mathematical reference tests.
- Reproducible randomized audits.
- Persistence tests.
- Corruption detection tests.
- Responsive layout tests.
- Regression tests.

### 11.2 Run All Tests

```bash
PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider
```

### 11.3 Run Detailed Tests

```bash
python -m pytest -v --durations=10
```

### 11.4 Test Individual Subsystems

```bash
python -m pytest tests/scheduling/ -q

python -m pytest tests/memory/ -q

python -m pytest tests/filesystem/ -q

python -m pytest tests/integration/ -q

python -m pytest tests/core/ -q
```

### 11.5 Static Code Analysis

With Ruff installed:

```bash
python -m ruff check code/ tests/

python -m ruff format --check code/ tests/
```

### 11.6 Code Coverage

With Coverage.py installed:

```bash
python -m coverage run --branch --source=code -m pytest

python -m coverage report -m
```

### 11.7 Validation Status

Historical development milestones are documented in
the development log.

The latest architecture consolidation requires a new
complete regression run before final release.

For detailed procedures and acceptance criteria, see
[Test Plan](docs/testing/TEST_PLAN.md).

---

## 12. Project Structure

```text
ESINOS/
│
├── code/
│   ├── main.py
│   └── esinos/
│       ├── scheduling/
│       │   ├── algorithms/
│       │   └── models/
│       │
│       ├── memory/
│       │   ├── allocation/
│       │   ├── paging/
│       │   ├── replacement/
│       │   ├── virtual/
│       │   ├── tlb/
│       │   └── performance/
│       │
│       ├── filesystem/
│       │   ├── analysis/
│       │   ├── core/
│       │   ├── metadata/
│       │   └── storage/
│       │
│       └── ui/
│           ├── common/
│           ├── scheduling/
│           ├── memory/
│           └── filesystem/
│
├── tests/
│   ├── core/
│   ├── scheduling/
│   ├── memory/
│   ├── filesystem/
│   └── integration/
│
├── docs/
│   ├── development/
│   │   ├── DEVLOG.md
│   │   └── ROADMAP.md
│   ├── specifications/
│   │   ├── SPEC.md
│   │   └── FILESYSTEM_SPEC.md
│   └── testing/
│       └── TEST_PLAN.md
│
├── .gitignore
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

Generated files and individual Python modules are
omitted from this diagram for readability.

---

## 13. Documentation

| Document | Description |
|---|---|
| [Project Specification](docs/specifications/SPEC.md) | Functional and technical requirements |
| [File System Specification](docs/specifications/FILESYSTEM_SPEC.md) | Binary storage architecture |
| [Development Log](docs/development/DEVLOG.md) | Technical milestones and development history |
| [Development Roadmap](docs/development/ROADMAP.md) | Implementation progress and remaining work |
| [Test Plan](docs/testing/TEST_PLAN.md) | Testing strategy and acceptance criteria |

---

## 14. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Simulation engines and application logic |
| Rich | Terminal visualization |
| pytest | Automated testing |
| Ruff | Static analysis and formatting |
| Coverage.py | Code coverage analysis |
| Git | Version control |
| GitHub | Repository hosting |
| Ubuntu / WSL | Development environment |
| Visual Studio Code | Source code development |

---

## 15. Known Limitations

ESINOS intentionally simplifies real operating
system mechanisms.

### CPU Scheduling

- Single simulated CPU.
- No multicore scheduling.
- No real process execution.
- Zero context-switching overhead.
- Simplified process lifecycle.

### Memory Management

- Simplified memory hierarchy.
- No real physical memory management.
- No hardware-level MMU emulation.
- No actual operating system swapping.
- Offline OPT requires future reference knowledge.

### File System

- Fixed disk geometry.
- Maximum file size of 512 bytes.
- Maximum of 16 files.
- Flat root directory.
- Direct block pointers only.
- No permissions or ownership.
- No hard links or symbolic links.
- No journaling.
- No concurrent access support.
- No automatic corruption repair.
- No guaranteed power-loss durability.

These limitations define the educational scope
of the simulator.

---

## 16. Academic Context

ESINOS was developed as an individual academic
project within an Operating Systems course.

The project demonstrates practical implementation
of concepts related to:

- Process management.
- CPU scheduling.
- Memory allocation.
- Paging and address translation.
- Virtual memory.
- Page replacement.
- Translation Lookaside Buffers.
- Memory performance analysis.
- File system organization.
- Persistent storage.

### Academic Deliverables

| Deliverable | Description |
|---|---|
| Source code | Documented Python implementation |
| README.md | Project presentation and usage |
| Technical documentation | Architecture and specifications |
| Automated tests | Functional validation |
| report.pdf | Academic project report |
| demo.mp4 | Application demonstration |

The final report and demonstration video are
prepared as part of the academic delivery process.

---

## 17. Author

**Mohamed Maha**

Computer Engineering Student  
International University of Rabat (UIR)

Academic Project — Operating Systems

---

<div align="center">

### ESINOS

**Explore. Simulate. Understand.**

From operating system theory to practical simulation.

Developed with Python · Designed for learning

</div>
