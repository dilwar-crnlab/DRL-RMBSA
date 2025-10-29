# MATLAB (.mat) Files Explanation

This document explains the MATLAB files used in the DRL-RMBSA project, their structure, purpose, and how they're accessed in the code.

---

## Overview of .mat Files

The project uses **4 MATLAB files** that contain pre-computed network topology data for the **NSFNET** optical network:

| File | Size | Purpose |
|------|------|---------|
| `NSFNET_sd_pairs.mat` | 239 bytes | Source-Destination node pairs |
| `NSFNET_ksp_node_lists.mat` | 2.7 KB | K-Shortest Paths node sequences |
| `NSFNET_modulation_table.mat` | 3.2 KB | Modulation formats for each path/channel |
| `NSFNET_GSNR_table.mat` | 781 KB | Generalized Signal-to-Noise Ratio values |

---

## 1. How .mat Files Are Loaded

### A. Import Statement
```python
from scipy.io import loadmat
```

**`scipy.io.loadmat()`** is a Python function that reads MATLAB .mat files and converts them to Python dictionaries containing NumPy arrays.

### B. Loading Pattern (Lines 134-137 in DRL_Agent_Test.py)

```python
topology_name = 'NSFNET'
prefix = topology_name + '_'  # Creates 'NSFNET_'

# Load each .mat file and extract the specific variable
sd_pairs = loadmat(prefix + 'sd_pairs.mat')['sd_pairs']
ksp_node_lists = loadmat(prefix + 'ksp_node_lists.mat')['node_lists'].tolist()
modulation_table = loadmat(prefix + 'modulation_table.mat')['modulation_table']
GSNR_table = loadmat(prefix + 'GSNR_table.mat')['GSNR_table']
```

**How it works:**
1. `loadmat('NSFNET_sd_pairs.mat')` returns a dictionary like:
   ```python
   {
       '__header__': b'MATLAB 5.0 MAT-file...',
       '__version__': '1.0',
       '__globals__': [],
       'sd_pairs': array([[...], [...]])  # The actual data
   }
   ```

2. `['sd_pairs']` extracts just the data array, ignoring metadata

3. Result: NumPy array ready for Python processing

---

## 2. Detailed File Explanations

### File 1: `NSFNET_sd_pairs.mat` ✓

**Purpose:** Defines all Source-Destination (S-D) pairs in the network

**Structure:**
```python
# Shape: (N, 2) where N = number of S-D pairs
# Example:
sd_pairs = array([
    [0, 1],   # Pair 0: from node 0 to node 1
    [0, 2],   # Pair 1: from node 0 to node 2
    [0, 3],   # Pair 2: from node 0 to node 3
    ...
])
```

**Usage in Code (mbeon_env.py:189):**
```python
# Find which row corresponds to current source-destination pair
node_pair_array = np.array([int(x) for x in node_pair])
matches = np.all(sd_pairs == node_pair_array, axis=1)
matching_rows = np.where(matches)[0]
```

**What it does:** Maps a (source, destination) pair to an index for accessing other tables

---

### File 2: `NSFNET_ksp_node_lists.mat` ⭐

**Purpose:** Contains the K shortest paths between each S-D pair

**Raw Structure:**
```matlab
% MATLAB structure - nested cell arrays
node_lists{1}{1} = [0, 5, 8, 12]      % Path 1 for S-D pair 1
node_lists{1}{2} = [0, 2, 8, 12]      % Path 2 for S-D pair 1
node_lists{1}{3} = [0, 5, 7, 12]      % Path 3 for S-D pair 1
...
```

**Processing Required (Lines 28-34 in DRL_RMBSA_Train.py):**
```python
# Initial load - complex nested MATLAB structure
ksp_node_lists = loadmat(prefix + 'ksp_node_lists.mat')['node_lists'].tolist()

# Flatten the nested structure
a = []
for ele in ksp_node_lists:
    b = []
    for node_list in ele[0][0]:
        b.append(node_list.flatten())  # Convert to 1D array
    a.append(b)

# Final format: [sd_pairs, path_lists]
ksp_node_lists = [sd_pairs, a]
```

**Final Python Structure:**
```python
ksp_node_lists = [
    sd_pairs,           # Array of S-D pairs
    [                   # List of path lists
        [               # Paths for S-D pair 0
            [0, 5, 8, 12],      # Path 0
            [0, 2, 8, 12],      # Path 1
            [0, 5, 7, 12],      # Path 2
            ...
        ],
        [               # Paths for S-D pair 1
            [...],
            [...],
        ],
        ...
    ]
]
```

**Why the complex processing?**
- MATLAB stores data in nested cell arrays
- Python needs flattened lists for efficient indexing
- Pairing with sd_pairs allows fast lookup: `paths = ksp_node_lists[1][sd_pair_index]`

---

### File 3: `NSFNET_modulation_table.mat` 📡

**Purpose:** Specifies which modulation format can be used on each channel for each path

**Structure:**
```python
# Shape: (num_sd_pairs, num_paths, num_total_channels)
# Values: Integer codes for modulation formats
#   0 = Cannot use this channel
#   1 = BPSK
#   2 = QPSK
#   3 = 8-QAM
#   4 = 16-QAM
#   5 = 32-QAM
#   6 = 64-QAM
```

**Axes Swap (Line 25 in DRL_RMBSA_Train.py):**
```python
modulation_table = np.swapaxes(modulation_table, 1, 2)
```
**Why?** Converts from MATLAB's column-major to Python's row-major indexing

**Access Pattern (mbeon_env.py:198):**
```python
for idb in range(len(self.bands)):  # For each band (L, C, S)
    # Extract modulation formats for this path and band
    channels_modulation_format.append(
        modulation_table[
            matching_rows[0],                        # S-D pair index
            idp,                                     # Path index (0-4)
            self.bands_channels_range[idb]:          # Channel range start
            self.bands_channels_range[idb + 1]       # Channel range end
        ].astype(np.int32)
    )
```

**Example:**
```python
# For S-D pair 0, path 2, C-band (channels 80-160):
modulation = modulation_table[0, 2, 80:160]
# Result: array([4, 4, 4, 3, 3, 3, 2, 2, ...])
# Meaning: channels 0-2 can use 16-QAM, channels 3-5 can use 8-QAM, etc.
```

---

### File 4: `NSFNET_GSNR_table.mat` 📊

**Purpose:** Stores Generalized Signal-to-Noise Ratio (GSNR) for each channel on each path

**Structure:**
```python
# Shape: (num_sd_pairs, num_paths, num_total_channels)
# Values: Float (GSNR in dB)
# Higher GSNR = better signal quality
```

**Similar Processing:**
```python
GSNR_table = np.swapaxes(GSNR_table, 1, 2)
```

**Access Pattern (mbeon_env.py:199):**
```python
channels_GSNR.append(
    GSNR_table[
        matching_rows[0],                        # S-D pair index
        idp,                                     # Path index
        self.bands_channels_range[idb]:          # Channel range
        self.bands_channels_range[idb + 1]
    ].astype(np.int32)
)
```

**Physical Meaning:**
- GSNR determines **maximum achievable data rate**
- Lower GSNR → Must use simpler modulation → Lower capacity
- GSNR depends on:
  - Path length (longer = more signal degradation)
  - Number of optical amplifiers
  - Channel wavelength (different for L, C, S bands)

---

## 3. How Data Flows Through the Code

### Step 1: Load and Preprocess (DRL_RMBSA_Train.py)
```python
# Load raw .mat files
sd_pairs = loadmat(prefix + 'sd_pairs.mat')['sd_pairs']
ksp_node_lists = loadmat(prefix + 'ksp_node_lists.mat')['node_lists'].tolist()
modulation_table = loadmat(prefix + 'modulation_table.mat')['modulation_table']
GSNR_table = loadmat(prefix + 'GSNR_table.mat')['GSNR_table']

# Reshape for Python
modulation_table = np.swapaxes(modulation_table, 1, 2)
GSNR_table = np.swapaxes(GSNR_table, 1, 2)

# Process ksp_node_lists
a = []
for ele in ksp_node_lists:
    b = []
    for node_list in ele[0][0]:
        b.append(node_list.flatten())
    a.append(b)
ksp_node_lists = [sd_pairs, a]
```

### Step 2: Pass to Environment (DRL_RMBSA_Train.py:55-65)
```python
env_args = dict(
    topology=topology,
    ksp_node_lists=ksp_node_lists,      # ← Passed here
    modulation_table=modulation_table,  # ← Passed here
    GSNR_table=GSNR_table,              # ← Passed here
    bands=('L', 'C', 'S'),
    ...
)

env = gym.make("DRL-RMBSA-v0", **env_args)
```

### Step 3: Environment Initialization (mbeon_env.py:75)
```python
self.generate_modulation_and_GSNR_table(ksp_node_lists, modulation_table, GSNR_table)
```

### Step 4: Assign to Paths (mbeon_env.py:182-201)
```python
def generate_modulation_and_GSNR_table(self, ksp_node_lists, modulation_table, GSNR_table):
    sd_pairs, node_lists = ksp_node_lists

    for idx, (node_pair, path_list) in enumerate(self.k_shortest_paths.items()):
        # Find index for this S-D pair
        node_pair_array = np.array([int(x) for x in node_pair])
        matches = np.all(sd_pairs == node_pair_array, axis=1)
        matching_rows = np.where(matches)[0]

        # For each path between this S-D pair
        for idp, path in enumerate(path_list):
            channels_modulation_format = []
            channels_GSNR = []

            # For each band (L, C, S)
            for idb in range(len(self.bands)):
                # Extract modulation formats for this band's channels
                channels_modulation_format.append(
                    modulation_table[matching_rows[0], idp,
                                   self.bands_channels_range[idb]:
                                   self.bands_channels_range[idb + 1]]
                )

                # Extract GSNR values for this band's channels
                channels_GSNR.append(
                    GSNR_table[matching_rows[0], idp,
                             self.bands_channels_range[idb]:
                             self.bands_channels_range[idb + 1]]
                )

            # Attach to path object
            path.channels_modulation_format = channels_modulation_format
            path.channels_GSNR = channels_GSNR
```

### Step 5: Used During Action Selection
When the agent needs to choose a path and spectrum allocation:
1. Environment retrieves current S-D pair
2. Looks up available paths from `ksp_node_lists`
3. For each path, checks `modulation_table` and `GSNR_table`
4. Creates action mask: valid actions have modulation > 0 and sufficient GSNR
5. Agent selects from valid actions only

---

## 4. Bands and Channel Ranges

### Band Configuration (mbeon_env.py:73-74)
```python
self.bands = ('L', 'C', 'S')
self.bands_slots = dict(L=80, C=80, S=108, E=160)
```

### Channel Range Calculation (mbeon_env.py:74)
```python
self.bands_channels_range = list(itertools.accumulate([0] + [self.bands_slots[band] for band in self.bands]))
# Result: [0, 80, 160, 268]
```

**Meaning:**
- **L-band**: Channels 0-79 (80 channels)
- **C-band**: Channels 80-159 (80 channels)
- **S-band**: Channels 160-267 (108 channels)
- **Total**: 268 channels

### Indexing Example
```python
# To get C-band modulation formats for path 3:
c_band_index = 1  # C is second band
start = self.bands_channels_range[1]  # 80
end = self.bands_channels_range[2]    # 160

c_band_modulations = modulation_table[sd_pair_idx, 3, 80:160]
# Returns 80 modulation format values
```

---

## 5. Summary: Data Access Pattern

```
┌─────────────────────┐
│   Load .mat Files   │
│  (scipy.io.loadmat) │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Preprocess Data    │
│  • Swap axes        │
│  • Flatten lists    │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Pass to Environment │
│   (env_args dict)   │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Environment Init    │
│ • Match S-D pairs   │
│ • Extract per-path  │
│   modulation/GSNR   │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  Attach to Path     │
│      Objects        │
│ path.channels_      │
│   modulation_format │
│ path.channels_GSNR  │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│   Runtime Access    │
│ • Action masking    │
│ • Path selection    │
│ • Quality checks    │
└─────────────────────┘
```

---

## 6. Key Takeaways

1. **.mat files are pre-computed** offline using network simulation/calculation tools
   - Saves computational time during training
   - Ensures consistent physical layer constraints

2. **scipy.io.loadmat()** converts MATLAB data to Python NumPy arrays
   - Returns dictionary with variable names as keys
   - Requires axis swapping due to MATLAB's column-major layout

3. **Data is hierarchical**: S-D pair → Path → Band → Channel
   - Each level indexed separately
   - Efficient lookup using NumPy array slicing

4. **Physical constraints embedded in data**:
   - `modulation_table`: Which modulation formats are feasible
   - `GSNR_table`: Signal quality for each channel
   - Together they determine **valid actions** for the RL agent

5. **Preprocessing is crucial**:
   - Flatten nested MATLAB structures
   - Swap axes for correct indexing
   - Combine with sd_pairs for efficient lookup

---

## File Locations

```
DRL-RMBSA/
├── NSFNET_sd_pairs.mat          ← Source-destination pairs
├── NSFNET_ksp_node_lists.mat    ← K-shortest paths
├── NSFNET_modulation_table.mat  ← Modulation formats
├── NSFNET_GSNR_table.mat        ← Signal quality values
└── DRL_RMBSA_Train.py           ← Where files are loaded
```

---

## Related Code References

- **Loading**: `DRL_RMBSA_Train.py:20-34`, `DRL_Agent_Test.py:134-147`
- **Preprocessing**: `DRL_RMBSA_Train.py:25-34`
- **Environment initialization**: `env/mbeon_env.py:75`, `env/mbeon_env.py:182-201`
- **Runtime usage**: `env/mbeon_env.py:198-199` (during action validation)
