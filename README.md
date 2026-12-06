
<div align="center">

# ⚡ E S I N O S

### Educational Operating System Simulator

**Explore OS concepts. Visualize algorithms. Learn by simulation.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-WSL-E95420?style=for-the-badge&logo=ubuntu&logoColor=white)
![Rich](https://img.shields.io/badge/Terminal-Rich-0891B2?style=for-the-badge)
![Pytest](https://img.shields.io/badge/Testing-Pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)

[Features](#-features) ·
[Installation](#-getting-started) ·
[Usage](#-usage) ·
[Documentation](#-documentation)

---

**4 CPU Algorithms · 6 Memory Labs · 13 Interactive Modules**

</div>

## 💡 What is ESINOS?

ESINOS is an interactive operating system simulator built
with Python.

It transforms theoretical OS concepts into practical,
visual, and interactive simulations, entirely in user space.

No kernel modification. No complex setup.
Just operating system concepts brought to life.

## 🚀 Features

| Module | What's inside |
| :--- | :--- |
| ⚙️ **CPU Scheduling** | FCFS, SJF, Round Robin, Priority |
| 📊 **Performance Analysis** | Gantt charts, scheduling metrics, algorithm comparison |
| 🧩 **Memory Allocation** | First Fit, Best Fit, Worst Fit |
| 📄 **Paging** | Page tables and address translation |
| 🔄 **Page Replacement** | FIFO, LRU, Optimal |
| 💾 **Virtual Memory** | Demand paging and page fault handling |
| ⚡ **TLB** | FIFO and LRU cache policies |
| ⏱️ **EAT** | Memory access performance analysis |
| 🗂️ **File System** | Persistent virtual disk, inodes, file operations |
| 🔍 **Step Explorer** | Step-by-step simulation analysis |
| 🎨 **Terminal UI** | Interactive dashboards powered by Rich |

## 🏗️ Architecture

```mermaid
flowchart TD
    A["⚡ ESINOS"] --> B["Application Controller"]
    B --> C["Terminal Interface"]
    C --> D["CPU Scheduling"]
    C --> E["Memory Management"]
    C --> F["File System"]

    style A fill:#0891B2,stroke:#22D3EE,color:#fff
    style D fill:#2563EB,stroke:#60A5FA,color:#fff
    style E fill:#7C3AED,stroke:#C084FC,color:#fff
    style F fill:#0D9488,stroke:#2DD4BF,color:#fff
```

Built around three independent simulation engines,
with a dedicated presentation layer.

## 📦 Getting Started

**Requirements:** Python 3.14, Git, Linux or WSL.

Clone the repository:

```bash
git clone https://github.com/mohamedmaha/esinos.git
cd esinos
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Launch ESINOS:

```bash
python code/main.py
```

## 🎮 Usage

### Interactive Mode

```text
             E S I N O S
   Educational Operating System Simulator

   CPU SCHEDULING
   [1]  FCFS
   [2]  SJF
   [3]  Round Robin
   [4]  Priority
   [5]  Compare All Algorithms
   [6]  Custom Scheduling

   MEMORY MANAGEMENT
   [7]  Memory Allocation
   [8]  Paging & Address Translation
   [9]  Page Replacement
   [10] Virtual Memory
   [11] TLB Management
   [12] Effective Access Time

   FILE SYSTEM
   [13] Inode-Based File System

   [0]  Exit
```

### Command-Line Mode

| Command | Description |
|---|---|
| `python code/main.py --demo-fcfs` | FCFS demonstration |
| `python code/main.py --demo-sjf` | SJF demonstration |
| `python code/main.py --demo-rr --quantum 3` | Round Robin demonstration |
| `python code/main.py --demo-priority` | Priority demonstration |
| `python code/main.py --compare-all --quantum 2` | Compare all four algorithms |
| `python code/main.py --help` | Available commands |

## 🧪 Simulation Example

Page replacement with three physical frames:

```text
Reference sequence:
7 0 1 2 0 3 0 4 2 3 0 3 2
```

| Algorithm | Page Faults | Page Hits |
|---|---:|---:|
| FIFO | 10 | 3 |
| LRU | 9 | 4 |
| OPT | 7 | 6 |

An example of how ESINOS makes algorithm behavior
measurable and easy to understand.

## 💾 Persistent File System

A fully simulated inode-based file system stored
in a binary virtual disk.

| Property | Value |
|---|---:|
| Virtual disk | 10,320 bytes |
| Data capacity | 8,192 bytes |
| Data blocks | 128 |
| Block size | 64 bytes |
| Maximum files | 16 |
| Maximum file size | 512 bytes |

Supports file creation, reading, writing, deletion,
storage inspection, and consistency checking.

> Data is stored in `esinos.disk`.
> Back up this file before deleting or formatting it.

## 🛡️ Testing

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the complete test suite:

```bash
python -m pytest -q
```

The project uses unit tests, integration tests,
randomized audits, and regression testing.

Final regression validation of the consolidated
architecture is pending.

## 📁 Project Structure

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
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 📚 Documentation

| Document | Description |
|---|---|
| [Project Specification](docs/specifications/SPEC.md) | System requirements |
| [File System Specification](docs/specifications/FILESYSTEM_SPEC.md) | Storage architecture |
| [Development Log](docs/development/DEVLOG.md) | Development history |
| [Roadmap](docs/development/ROADMAP.md) | Project milestones |
| [Test Plan](docs/testing/TEST_PLAN.md) | Validation strategy |

## 🎓 About

ESINOS is an individual academic project developed
as part of an Operating Systems course.

It is an educational simulator, not a bootable
operating system or a replacement for a real kernel.

**Mohamed Maha**  
Computer Engineering Student  
International University of Rabat — UIR

---

<div align="center">

### ⚡ ESINOS

**Learn by building. Understand by simulating.**

Made with Python and curiosity.

⭐ If you find this project interesting, consider starring it.

</div>
