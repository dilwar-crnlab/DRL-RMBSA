# MATLAB Tables to NSFNET Topology Mapping

## Complete Guide to Understanding the Data Structure Mapping

This document explains how the MATLAB (.mat) files map to the actual NSFNET optical network topology, showing the complete data flow from physical network to runtime data structures.

---

## 1. NSFNET Topology Overview

### What is NSFNET?

**NSFNET** (National Science Foundation Network) is a well-known reference topology in networking research. It represents a **backbone optical network** in the United States.

### Network Structure
- **14 nodes** (network switching points/cities)
- **21 bidirectional links** (optical fiber connections)
- **Full mesh connectivity** for service requests (any node can communicate with any other node)

### Node Numbering
Nodes are labeled `0` through `13`:
```
Node 0: Seattle/Pac NW
Node 1: Bay Area/CA
Node 2: Southern CA
Node 3: Utah
Node 4: Colorado
Node 5: Nebraska
Node 6: Texas/South
Node 7: Illinois/Chicago
Node 8: Georgia/Atlanta
Node 9: Michigan/Detroit
Node 10: Pennsylvania/Pittsburgh
Node 11: New York/NYC
Node 12: DC/Mid-Atlantic
Node 13: DC/Maryland
```

### Network Topology Diagram (Conceptual)
```
          0 (Seattle)
           |
           1 (Bay Area) --- 2 (SoCal)
           |
           3 (Utah) --- 4 (Colorado) --- 5 (Nebraska) --- 7 (Chicago) --- 9 (Michigan)
                                         |                |                 |
                                         6 (Texas)        10 (Pittsburgh)---11 (NYC)
                                                          |                  |
                                                          8 (Atlanta)        12 (DC)
                                                                             |
                                                                             13 (MD)
```
*(Note: This is simplified; actual topology has more connections)*

---

## 2. File Structure and Sizes

| File | Size | Purpose | Dimensions |
|------|------|---------|------------|
| `NSFNET_5-paths_6-modulations.h5` | 46 KB | Topology graph | NetworkX pickle |
| `NSFNET_sd_pairs.mat` | 239 bytes | S-D node pairs | (91, 2) |
| `NSFNET_ksp_node_lists.mat` | 2.7 KB | Path node sequences | Nested cells |
| `NSFNET_modulation_table.mat` | 3.2 KB | Modulation formats | (91, 5, 268) |
| `NSFNET_GSNR_table.mat` | 781 KB | Signal quality | (91, 5, 268) |

---

## 3. Understanding Source-Destination (S-D) Pairs

### 3.1 Why 91 S-D Pairs?

With 14 nodes, you might expect `14 × 13 = 182` directed pairs (every node to every other node).

However, **the .mat files use UNDIRECTED pairs** and later handle bidirectional symmetry in code:

```
Number of unique unordered pairs = C(14, 2) = 14! / (2! × 12!) = 91
```

### 3.2 Structure of `NSFNET_sd_pairs.mat`

```python
sd_pairs = loadmat('NSFNET_sd_pairs.mat')['sd_pairs']
# Shape: (91, 2)
```

**Example content:**
```python
array([
    [0, 1],   # Row 0: Node 0 ↔ Node 1 (Seattle ↔ Bay Area)
    [0, 2],   # Row 1: Node 0 ↔ Node 2 (Seattle ↔ SoCal)
    [0, 3],   # Row 2: Node 0 ↔ Node 3 (Seattle ↔ Utah)
    ...
    [1, 2],   # Row 13: Node 1 ↔ Node 2 (Bay Area ↔ SoCal)
    [1, 3],   # Row 14: Node 1 ↔ Node 3 (Bay Area ↔ Utah)
    ...
    [12, 13], # Row 90: Node 12 ↔ Node 13 (DC ↔ Maryland)
])
```

**Ordering:** Lexicographic (sorted by source first, then destination)

### 3.3 Bidirectional Handling (mbeon_env.py:185-187)

```python
for idx, (node_pair, path_list) in enumerate(self.k_shortest_paths.items()):
    if idx % 2 == 1:
        # For reverse direction, reuse forward direction data
        self.k_shortest_paths[node_pair] = self.k_shortest_paths[(node_pair[1], node_pair[0])]
        continue
```

**What this does:**
- Topology contains **both** `(0, 1)` and `(1, 0)` as separate entries
- .mat files only store data for **one direction** (e.g., `(0, 1)`)
- For the reverse direction `(1, 0)`, the code **copies** the data from `(0, 1)`
- This assumes **symmetric paths** (same physical route in both directions)

**Example:**
```python
# .mat file contains data for (0, 1) at row 0
sd_pairs[0] = [0, 1]

# Topology has both:
topology.k_shortest_paths[(0, 1)]  # Uses sd_pairs row 0
topology.k_shortest_paths[(1, 0)]  # Also uses sd_pairs row 0 (copied)
```

---

## 4. K-Shortest Paths Mapping

### 4.1 Structure of `NSFNET_ksp_node_lists.mat`

This file contains **5 shortest paths** for each of the 91 S-D pairs.

**Nested MATLAB cell array structure:**
```matlab
% MATLAB structure
node_lists{1}{1} = [0, 1]           % S-D pair 0, Path 0: Direct link
node_lists{1}{2} = [0, 3, 4, 5, 1]  % S-D pair 0, Path 1: Via Utah, Colorado, Nebraska
node_lists{1}{3} = [0, 3, 4, 7, 1]  % S-D pair 0, Path 2: Via Utah, Colorado, Chicago
node_lists{1}{4} = [0, 3, 1]        % S-D pair 0, Path 3: Via Utah
node_lists{1}{5} = [0, 2, 1]        % S-D pair 0, Path 4: Via SoCal

node_lists{2}{1} = [0, 2]           % S-D pair 1, Path 0: Direct link
node_lists{2}{2} = [0, 1, 2]        % S-D pair 1, Path 1: Via Bay Area
...
```

### 4.2 Python Preprocessing (DRL_RMBSA_Train.py:28-34)

The nested MATLAB structure must be flattened for Python:

```python
ksp_node_lists = loadmat('NSFNET_ksp_node_lists.mat')['node_lists'].tolist()

# Flatten nested structure
a = []
for ele in ksp_node_lists:           # For each S-D pair (91 total)
    b = []
    for node_list in ele[0][0]:      # For each of 5 paths
        b.append(node_list.flatten()) # Convert to 1D array
    a.append(b)

# Combine with sd_pairs
ksp_node_lists = [sd_pairs, a]
```

**Result structure:**
```python
ksp_node_lists = [
    sd_pairs,                        # Array (91, 2)
    [                                # List of 91 S-D pairs
        [                            # S-D pair 0 (nodes 0→1)
            array([0, 1]),           # Path 0
            array([0, 3, 4, 5, 1]),  # Path 1
            array([0, 3, 4, 7, 1]),  # Path 2
            array([0, 3, 1]),        # Path 3
            array([0, 2, 1]),        # Path 4
        ],
        [                            # S-D pair 1 (nodes 0→2)
            array([0, 2]),           # Path 0
            array([0, 1, 2]),        # Path 1
            ...
        ],
        ...                          # 89 more S-D pairs
    ]
]
```

### 4.3 Mapping to Topology (mbeon_env.py:182-201)

During environment initialization, paths from `ksp_node_lists` are matched to the topology graph:

```python
def generate_modulation_and_GSNR_table(self, ksp_node_lists, modulation_table, GSNR_table):
    sd_pairs, node_lists = ksp_node_lists

    # Iterate through all paths in topology
    for idx, (node_pair, path_list) in enumerate(self.k_shortest_paths.items()):
        # Skip reverse directions (handled by copying)
        if idx % 2 == 1:
            self.k_shortest_paths[node_pair] = self.k_shortest_paths[(node_pair[1], node_pair[0])]
            continue

        # Find which row in sd_pairs matches this node_pair
        node_pair_array = np.array([int(x) for x in node_pair])
        matches = np.all(sd_pairs == node_pair_array, axis=1)
        matching_rows = np.where(matches)[0]
        # matching_rows is a single-element array, e.g., [42]

        # For each of the 5 paths
        for idp, path in enumerate(path_list):
            # Ensure path.node_list matches the .mat file
            if not np.all(np.array([int(x) for x in path.node_list]) == node_lists[matching_rows[0]][idp]):
                path.node_list = [str(element) for element in node_lists[matching_rows[0]][idp]]

            # Extract modulation and GSNR data (explained in next section)
            ...
```

**Key Steps:**
1. **Match node pair**: Find which row in `sd_pairs` corresponds to `(source, dest)`
2. **Index into node_lists**: Use matching row to get the 5 paths
3. **Update path.node_list**: Ensure topology path matches .mat file path
4. **Extract data**: Use the same row index to get modulation/GSNR data

---

## 5. Modulation and GSNR Table Mapping

### 5.1 Table Dimensions

Both tables have the same structure:

```python
modulation_table.shape = (91, 5, 268)
GSNR_table.shape = (91, 5, 268)
```

**Interpretation:**
- **Dimension 0 (91)**: S-D pair index (matches row in `sd_pairs`)
- **Dimension 1 (5)**: Path index (0-4, one of K=5 shortest paths)
- **Dimension 2 (268)**: Channel index (across all bands L+C+S)

### 5.2 Channel Breakdown by Band

The 268 channels are divided into 3 frequency bands:

```python
bands = ('L', 'C', 'S')
bands_slots = {'L': 80, 'C': 80, 'S': 108}

# Cumulative ranges: [0, 80, 160, 268]
bands_channels_range = [0, 80, 160, 268]
```

| Band | Channel Range | Count | Frequency Range |
|------|---------------|-------|-----------------|
| **L** | 0-79 | 80 | ~1570-1610 nm |
| **C** | 80-159 | 80 | ~1530-1565 nm |
| **S** | 160-267 | 108 | ~1460-1530 nm |

### 5.3 Indexing Example

**Task:** Get modulation formats for C-band on Path 2 from Node 3 to Node 7

**Step 1:** Find S-D pair index
```python
# Find row in sd_pairs where [source, dest] = [3, 7]
node_pair_array = np.array([3, 7])
matches = np.all(sd_pairs == node_pair_array, axis=1)
matching_rows = np.where(matches)[0]
# Result: matching_rows = [25]  (example index)
```

**Step 2:** Extract C-band modulation data
```python
sd_pair_idx = 25    # From step 1
path_idx = 2        # Path 2
band_idx = 1        # C-band (0=L, 1=C, 2=S)

# C-band channels: 80-160
c_band_start = 80
c_band_end = 160

c_band_modulations = modulation_table[
    sd_pair_idx,         # Row 25
    path_idx,            # Path 2
    c_band_start:c_band_end  # Channels 80-159
]

# Result: Array of 80 values, e.g.
# [4, 4, 4, 3, 3, 3, 2, 2, 1, 0, ...]
```

**Step 3:** Attach to path object
```python
path = topology.k_shortest_paths[(3, 7)][2]  # Path 2
path.channels_modulation_format[1] = c_band_modulations  # C-band
```

---

## 6. Complete Mapping Flow: Example Walkthrough

### Scenario: Connection Request from Node 5 (Nebraska) to Node 11 (NYC)

#### Step 1: Environment Setup (DRL_RMBSA_Train.py)

```python
# Load all data files
sd_pairs = loadmat('NSFNET_sd_pairs.mat')['sd_pairs']
ksp_node_lists = loadmat('NSFNET_ksp_node_lists.mat')['node_lists'].tolist()
modulation_table = loadmat('NSFNET_modulation_table.mat')['modulation_table']
GSNR_table = loadmat('NSFNET_GSNR_table.mat')['GSNR_table']

# Preprocess
modulation_table = np.swapaxes(modulation_table, 1, 2)  # Swap axes
GSNR_table = np.swapaxes(GSNR_table, 1, 2)

# Flatten node lists
a = []
for ele in ksp_node_lists:
    b = []
    for node_list in ele[0][0]:
        b.append(node_list.flatten())
    a.append(b)
ksp_node_lists = [sd_pairs, a]

# Load topology
with open('NSFNET_5-paths_6-modulations.h5', 'rb') as f:
    topology = pickle.load(f)
```

#### Step 2: Find S-D Pair Index in sd_pairs

```python
# Looking for Node 5 → Node 11
target_pair = np.array([5, 11])

# Search in sd_pairs
matches = np.all(sd_pairs == target_pair, axis=1)
sd_pair_index = np.where(matches)[0][0]

# Let's say sd_pair_index = 42 (example)
print(f"S-D pair (5, 11) is at index {sd_pair_index}")
```

#### Step 3: Retrieve K-Shortest Paths

```python
# Extract path node lists from ksp_node_lists
_, node_lists = ksp_node_lists
paths_for_5_to_11 = node_lists[sd_pair_index]

print(f"5 shortest paths from Node 5 to Node 11:")
for i, path in enumerate(paths_for_5_to_11):
    print(f"  Path {i}: {path}")

# Example output:
# Path 0: [5, 7, 10, 11]      (Nebraska → Chicago → Pittsburgh → NYC)
# Path 1: [5, 7, 9, 10, 11]   (Nebraska → Chicago → Michigan → Pittsburgh → NYC)
# Path 2: [5, 4, 7, 10, 11]   (Nebraska → Colorado → Chicago → Pittsburgh → NYC)
# Path 3: [5, 7, 10, 12, 11]  (Nebraska → Chicago → Pittsburgh → DC → NYC)
# Path 4: [5, 6, 8, 10, 11]   (Nebraska → Texas → Atlanta → Pittsburgh → NYC)
```

#### Step 4: Extract Modulation and GSNR Data for Each Path

```python
# For Path 0: [5, 7, 10, 11]
path_idx = 0
bands = ('L', 'C', 'S')
bands_channels_range = [0, 80, 160, 268]

# Extract data for each band
for band_idx, band in enumerate(bands):
    start_ch = bands_channels_range[band_idx]
    end_ch = bands_channels_range[band_idx + 1]

    # Get modulation formats
    modulation = modulation_table[
        sd_pair_index,  # 42
        path_idx,       # 0
        start_ch:end_ch
    ]

    # Get GSNR values
    gsnr = GSNR_table[
        sd_pair_index,  # 42
        path_idx,       # 0
        start_ch:end_ch
    ]

    print(f"Band {band}: {len(modulation)} channels")
    print(f"  Modulation sample: {modulation[:5]}")
    print(f"  GSNR sample: {gsnr[:5]}")

# Example output:
# Band L: 80 channels
#   Modulation sample: [3 3 3 2 2]
#   GSNR sample: [18 18 17 15 15]
# Band C: 80 channels
#   Modulation sample: [4 4 4 3 3]
#   GSNR sample: [22 22 21 19 18]
# Band S: 108 channels
#   Modulation sample: [4 4 3 3 3]
#   GSNR sample: [20 20 18 18 17]
```

#### Step 5: Attach to Topology Path Objects

```python
# Get path object from topology
path_object = topology.graph['ksp'][(5, 11)][path_idx]

# Initialize storage
channels_modulation_format = []
channels_GSNR = []

# Split data by band
for band_idx in range(len(bands)):
    start_ch = bands_channels_range[band_idx]
    end_ch = bands_channels_range[band_idx + 1]

    channels_modulation_format.append(
        modulation_table[sd_pair_index, path_idx, start_ch:end_ch].astype(np.int32)
    )

    channels_GSNR.append(
        GSNR_table[sd_pair_index, path_idx, start_ch:end_ch].astype(np.int32)
    )

# Attach to path object
path_object.channels_modulation_format = channels_modulation_format
path_object.channels_GSNR = channels_GSNR

# Now accessible as:
# path_object.channels_modulation_format[0]  # L-band (80 values)
# path_object.channels_modulation_format[1]  # C-band (80 values)
# path_object.channels_modulation_format[2]  # S-band (108 values)
```

#### Step 6: Runtime Access During Request Processing

```python
# When a 1000 Gbps request arrives for Node 5 → Node 11
current_service.source = 5
current_service.destination = 11
current_service.bit_rate = 1000  # Gbps

# Agent evaluates Path 0, C-band
path = topology.graph['ksp'][(5, 11)][0]
band_id = 1  # C-band

# Check which channels are free
slots_state = np.prod(
    channels_map[band_id][path.links_id, :],
    axis=0
).flatten()
# slots_state: [1, 1, 0, 1, 1, 0, 1, 1, ...]  (1=free, 0=occupied)

# Calculate capacity using stored modulation data
all_channels_capacity = (
    path.channels_modulation_format[band_id]  # [4,4,4,3,3,3,2,2,...]
    * slots_state                              # [1,1,0,1,1,0,1,1,...]
    * 100                                      # Basic capacity
)
# Result: [400, 400, 0, 300, 300, 0, 200, 200, ...] Gbps

# Check if sufficient
if np.sum(all_channels_capacity) >= 1000:
    print("✓ This path+band can serve the request")
    channels = select_channels(all_channels_capacity, 1000)
else:
    print("✗ Insufficient capacity, try another path/band")
```

---

## 7. Key Mapping Rules Summary

### Rule 1: S-D Pair to Row Index

```
Row index in modulation_table/GSNR_table = Row index in sd_pairs where [source, dest] matches
```

**Code:**
```python
node_pair_array = np.array([source, dest])
matches = np.all(sd_pairs == node_pair_array, axis=1)
row_index = np.where(matches)[0][0]
```

### Rule 2: Path to Column Index

```
Column index = Path number (0-4) among K-shortest paths for that S-D pair
```

**Code:**
```python
path_index = 0  # First shortest path
path_index = 1  # Second shortest path
...
path_index = 4  # Fifth shortest path
```

### Rule 3: Band to Channel Range

```
L-band: channels [0:80]
C-band: channels [80:160]
S-band: channels [160:268]
```

**Code:**
```python
band_id = 0  # L-band
start = 0
end = 80

band_id = 1  # C-band
start = 80
end = 160

band_id = 2  # S-band
start = 160
end = 268
```

### Rule 4: Bidirectional Symmetry

```
Data for (dest, source) = Data for (source, dest)
```

**Code:**
```python
# Both use the same data
topology.k_shortest_paths[(5, 11)] = <data from sd_pairs row 42>
topology.k_shortest_paths[(11, 5)] = <data from sd_pairs row 42>  # Same!
```

---

## 8. Verification: Ensuring Correct Mapping

### Check 1: S-D Pair Count

```python
# NSFNET has 14 nodes
n_nodes = 14
n_directed_pairs = n_nodes * (n_nodes - 1)  # 182
n_undirected_pairs = n_nodes * (n_nodes - 1) // 2  # 91

assert sd_pairs.shape[0] == n_undirected_pairs
print(f"✓ Correct: {sd_pairs.shape[0]} S-D pairs")
```

### Check 2: Path Count per S-D Pair

```python
_, node_lists = ksp_node_lists
for sd_idx, paths in enumerate(node_lists):
    assert len(paths) == 5, f"S-D pair {sd_idx} has {len(paths)} paths (expected 5)"
print("✓ All S-D pairs have exactly 5 paths")
```

### Check 3: Table Dimensions

```python
assert modulation_table.shape == (91, 5, 268)
assert GSNR_table.shape == (91, 5, 268)
print("✓ Table dimensions correct")
```

### Check 4: Node List Consistency

```python
# Ensure topology paths match .mat file paths
for node_pair, path_list in topology.graph['ksp'].items():
    if idx % 2 == 1:
        continue  # Skip reverse directions

    node_pair_array = np.array([int(x) for x in node_pair])
    matches = np.all(sd_pairs == node_pair_array, axis=1)
    row_idx = np.where(matches)[0][0]

    for path_idx, path in enumerate(path_list):
        topo_nodes = np.array([int(x) for x in path.node_list])
        mat_nodes = node_lists[row_idx][path_idx]

        assert np.all(topo_nodes == mat_nodes), \
            f"Mismatch for {node_pair}, path {path_idx}"

print("✓ Topology and .mat file paths consistent")
```

---

## 9. Visual Summary: Data Flow Diagram

```
┌──────────────────────────────────────────────────────────────┐
│                      NSFNET TOPOLOGY                          │
│  - 14 nodes (0-13)                                           │
│  - 21 bidirectional links                                     │
│  - 91 unique S-D pairs (C(14,2))                             │
│  - 5 paths per S-D pair                                      │
└──────────────────────┬───────────────────────────────────────┘
                       │
                       ├─────────────────────────────┐
                       ▼                             ▼
          ┌────────────────────────┐    ┌────────────────────────┐
          │  NSFNET_sd_pairs.mat   │    │ NSFNET_ksp_node_lists  │
          │  Shape: (91, 2)        │    │ Nested cell array      │
          │                        │    │ 91 × 5 paths           │
          │  [0, 1] → Row 0        │    │                        │
          │  [0, 2] → Row 1        │    │ Row 0, Path 0: [0,1]   │
          │  ...                   │    │ Row 0, Path 1: [0,3,1] │
          │  [12,13] → Row 90      │    │ ...                    │
          └────────────┬───────────┘    └────────────┬───────────┘
                       │                             │
                       │                             │
                       └──────────┬──────────────────┘
                                  │
                                  ▼
                   ┌──────────────────────────┐
                   │  Python Preprocessing    │
                   │  • Swap axes             │
                   │  • Flatten lists         │
                   │  • Combine structures    │
                   └──────────┬───────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
  ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐
  │ modulation_table │ │  GSNR_table  │ │ ksp_node_lists   │
  │ (91, 5, 268)     │ │ (91, 5, 268) │ │ [sd_pairs, paths]│
  └────────┬─────────┘ └──────┬───────┘ └────────┬─────────┘
           │                  │                  │
           └──────────────────┼──────────────────┘
                              │
                              ▼
              ┌───────────────────────────────────┐
              │  generate_modulation_and_GSNR_    │
              │  table(ksp_node_lists, ...)       │
              │                                   │
              │  For each (source, dest):        │
              │    1. Find row in sd_pairs       │
              │    2. Extract 5 paths from index │
              │    3. Split 268 channels by band │
              │    4. Attach to path objects     │
              └───────────────┬───────────────────┘
                              │
                              ▼
              ┌───────────────────────────────────┐
              │  Runtime Data Structure           │
              │                                   │
              │  path.channels_modulation_format  │
              │    [0]: L-band (80 channels)      │
              │    [1]: C-band (80 channels)      │
              │    [2]: S-band (108 channels)     │
              │                                   │
              │  path.channels_GSNR               │
              │    [0]: L-band (80 values)        │
              │    [1]: C-band (80 values)        │
              │    [2]: S-band (108 values)       │
              └───────────────┬───────────────────┘
                              │
                              ▼
              ┌───────────────────────────────────┐
              │  DRL Agent Action Selection       │
              │                                   │
              │  capacity = modulation            │
              │           × availability          │
              │           × 100 Gbps              │
              │                                   │
              │  if capacity >= request:          │
              │      provision_service()          │
              └───────────────────────────────────┘
```

---

## 10. Common Questions & Answers

### Q1: Why is there a separate topology.h5 file?

**A:** The `.h5` file contains the **NetworkX graph structure** with:
- Node positions (for visualization)
- Edge lengths (fiber lengths in km)
- Pre-computed K-shortest paths
- Network metadata

The `.mat` files contain **physical layer data** (modulation, GSNR) computed from optical simulations.

### Q2: How are bidirectional paths handled?

**A:** The `.mat` files store data for **one direction only**. The code copies this data for the reverse direction (lines 185-187 in mbeon_env.py), assuming symmetric paths.

### Q3: What if paths in topology don't match .mat files?

**A:** Line 193-194 in `mbeon_env.py` handles this:
```python
if not np.all(np.array([int(x) for x in path.node_list]) == node_lists[matching_rows[0]][idp]):
    path.node_list = [str(element) for element in node_lists[matching_rows[0]][idp]]
```
The .mat file's node list **overrides** the topology's node list.

### Q4: Why 268 channels instead of a round number?

**A:** The total reflects the **actual channel capacity** in each optical band:
- **L-band**: 80 channels (extended L-band spectrum)
- **C-band**: 80 channels (conventional band, most commonly used)
- **S-band**: 108 channels (short wavelength band, wider spectrum)

These match the **ITU-T grid** specifications for multi-band systems.

### Q5: Can I use a different topology?

**A:** Yes! You need to create corresponding .mat files with:
1. `sd_pairs.mat`: All unique (source, dest) pairs
2. `ksp_node_lists.mat`: K paths for each S-D pair
3. `modulation_table.mat`: Modulation formats (computed via optical simulation)
4. `GSNR_table.mat`: Signal quality values (computed via optical simulation)
5. `topology.h5`: NetworkX graph pickle

The modulation and GSNR data typically come from tools like **VPItransmissionMaker** or **OptiSystem**.

---

## 11. Code Reference Locations

| Operation | File | Lines |
|-----------|------|-------|
| Load .mat files | `DRL_RMBSA_Train.py` | 20-23 |
| Swap axes | `DRL_RMBSA_Train.py` | 25-26 |
| Flatten node lists | `DRL_RMBSA_Train.py` | 28-34 |
| Load topology | `DRL_RMBSA_Train.py` | 37-38 |
| Map to topology | `env/mbeon_env.py` | 182-201 |
| Find S-D pair index | `env/mbeon_env.py` | 188-190 |
| Handle bidirectional | `env/mbeon_env.py` | 185-187 |
| Extract by band | `env/mbeon_env.py` | 197-199 |
| Runtime access | `env/DRL_RMBSA.py` | 171 |

---

## 12. Summary

### The Complete Mapping Chain

```
Physical Network (NSFNET)
    ↓
Topology Graph (.h5)
    ↓
S-D Pairs (.mat) ────→ Row Index (0-90)
    ↓
K Paths (.mat) ──────→ Column Index (0-4)
    ↓
Physical Simulation
    ↓
Modulation/GSNR (.mat) ─→ 268 Channels
    ↓
Split by Band
    ↓
Attach to Path Objects
    ↓
Runtime Capacity Calculation
    ↓
DRL Agent Action Masking
```

### Key Insight

**The .mat files bridge the gap between:**
- **Abstract network topology** (nodes, links, paths)
- **Physical optical layer** (signal quality, modulation formats)

This allows the DRL agent to make **physically valid decisions** without needing to understand optics—the constraints are embedded in the data!

---

## Related Documentation
- `MAT_FILES_EXPLANATION.md` - Detailed structure of .mat files
- `CHANNELS_MODULATION_FORMAT_EXPLANATION.md` - Runtime usage
- `README.md` - Project overview and setup
