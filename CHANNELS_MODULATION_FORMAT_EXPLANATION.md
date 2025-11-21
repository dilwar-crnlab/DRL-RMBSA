# Understanding `channels_modulation_format`

## Overview

`channels_modulation_format` is a **path attribute** that stores which modulation format can be used on each optical channel for that specific path. It's the key data structure that enforces **physical layer constraints** in optical networks.

---

## 1. Data Structure

### Type and Shape
```python
path.channels_modulation_format: List[np.ndarray]
# A list with one array per frequency band

# Structure:
[
    L_band_array,  # np.ndarray of shape (80,)  - L band channels 0-79
    C_band_array,  # np.ndarray of shape (80,)  - C band channels 80-159
    S_band_array,  # np.ndarray of shape (108,) - S band channels 160-267
]
```

### Values - Modulation Format Codes
Each array element is an integer representing the maximum modulation format:

| Code | Modulation | Bits/Symbol | Relative Capacity | Use Case |
|------|------------|-------------|-------------------|----------|
| **0** | **Invalid** | - | 0x | Cannot use this channel |
| **1** | BPSK | 1 | 1x | Very long paths, poor GSNR |
| **2** | QPSK | 2 | 2x | Long paths |
| **3** | 8-QAM | 3 | 3x | Medium paths |
| **4** | 16-QAM | 4 | 4x | Short paths |
| **5** | 32-QAM | 5 | 5x | Very short paths |
| **6** | 64-QAM | 6 | 6x | Ultra-short paths, excellent GSNR |

**Key Point:** Higher modulation = more capacity BUT requires better signal quality (higher GSNR)

---

## 2. Initialization (How It Gets Set)

### Step 1: Load from MATLAB File (DRL_RMBSA_Train.py:22)
```python
modulation_table = loadmat('NSFNET_modulation_table.mat')['modulation_table']
# Shape: (num_sd_pairs, num_paths, 268_total_channels)
# Example: (91, 5, 268) for 91 S-D pairs, 5 paths each, 268 channels

# Swap axes for Python indexing
modulation_table = np.swapaxes(modulation_table, 1, 2)
# Now shape: (91, 5, 268)
```

### Step 2: Pass to Environment (DRL_RMBSA_Train.py:55-65)
```python
env_args = dict(
    topology=topology,
    modulation_table=modulation_table,  # Passed here
    bands=('L', 'C', 'S'),
    ...
)
env = gym.make("DRL-RMBSA-v0", **env_args)
```

### Step 3: Split by Band and Assign to Paths (mbeon_env.py:182-201)
```python
def generate_modulation_and_GSNR_table(self, ksp_node_lists, modulation_table, GSNR_table):
    sd_pairs, node_lists = ksp_node_lists

    # Band channel ranges: [0, 80, 160, 268]
    self.bands_channels_range = [0, 80, 160, 268]

    for idx, (node_pair, path_list) in enumerate(self.k_shortest_paths.items()):
        # Find which row in modulation_table corresponds to this S-D pair
        node_pair_array = np.array([int(x) for x in node_pair])
        matches = np.all(sd_pairs == node_pair_array, axis=1)
        matching_rows = np.where(matches)[0]  # e.g., [42]

        # For each of the K paths (e.g., 5 paths)
        for idp, path in enumerate(path_list):
            channels_modulation_format = []

            # Split the 268 channels into 3 bands
            for idb in range(len(self.bands)):  # L=0, C=1, S=2
                # Extract channels for this band
                band_modulations = modulation_table[
                    matching_rows[0],                    # S-D pair index (e.g., 42)
                    idp,                                 # Path index (0-4)
                    self.bands_channels_range[idb]:      # Start (0, 80, or 160)
                    self.bands_channels_range[idb + 1]   # End (80, 160, or 268)
                ].astype(np.int32)

                channels_modulation_format.append(band_modulations)

            # Attach to the path object
            path.channels_modulation_format = channels_modulation_format
            #   [L_band_80_values, C_band_80_values, S_band_108_values]
```

**Result:** Each path object now has its modulation data split by band

---

## 3. Runtime Access Pattern

### A. During Preprocessing (Checking Available Actions)

**Location:** `DRL_RMBSA.py:171`, `DRL_RMBSA_PCA.py:71`, etc.

```python
def preprocessing(self):
    valid_actions = []
    actions_info = []

    # For each path to the destination
    for idp, path in enumerate(
        self.k_shortest_paths[self.current_service.source,
                             self.current_service.destination]):

        # For each frequency band (L, C, S)
        for band_id in range(self.num_bands):  # 0, 1, 2

            # Step 1: Get channel availability (which channels are free)
            slots_state = np.prod(
                self.channels_map[band_id][path.links_id, :],
                axis=0
            ).flatten()
            # slots_state: 1 = free, 0 = occupied
            # Shape: (80,) for L/C bands, (108,) for S band

            # Step 2: CRITICAL LINE - Calculate capacity
            all_channels_capacity = (
                path.channels_modulation_format[band_id]  # ← HERE!
                * slots_state
                * self.basic_channel_capacity
            )

            # Step 3: Check if total capacity is enough
            if np.sum(all_channels_capacity) < self.current_service.bit_rate:
                continue  # This path+band combo cannot serve the request

            # Step 4: Find which channels to use
            channels, num_required, channels_capacity = \
                self.get_first_available_channels(all_channels_capacity)

            # This action is valid!
            action_id = idp * self.num_bands + band_id
            valid_actions[action_id] = 1
            actions_info[action_id] = [path, band_id, channels]

    return valid_actions, actions_info, spectrum_obs
```

---

## 4. The Key Formula Explained

### The Capacity Calculation (Line 171 in DRL_RMBSA.py)

```python
all_channels_capacity = (
    path.channels_modulation_format[band_id]  # Modulation format per channel
    * slots_state                              # Channel availability (0 or 1)
    * self.basic_channel_capacity              # Base capacity per channel
)
```

**Breaking it down:**

#### Input Arrays (Example for C-band, 80 channels):
```python
# 1. Modulation format (what CAN be used)
path.channels_modulation_format[1]  # C-band (index 1)
= array([4, 4, 4, 3, 3, 3, 2, 2, 2, 0, 0, ...])
#        ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑
#       16Q 16Q 16Q 8Q 8Q 8Q QPK QPK QPK invalid

# 2. Slot state (what IS available)
slots_state = array([1, 1, 0, 1, 1, 1, 1, 0, 1, 1, 1, ...])
#                    ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑
#                  free free occ free free free free occ free free free

# 3. Basic capacity (constant)
self.basic_channel_capacity = 100  # Gbps per modulation level
```

#### Element-wise Multiplication:
```python
all_channels_capacity = array([4, 4, 4, 3, 3, 3, 2, 2, 2, 0, 0, ...])
                      * array([1, 1, 0, 1, 1, 1, 1, 0, 1, 1, 1, ...])
                      * 100

# Result:
= array([400, 400, 0, 300, 300, 300, 200, 0, 200, 0, 0, ...])
#         ↑    ↑   ↑   ↑    ↑    ↑    ↑   ↑   ↑   ↑  ↑
#        16QAM 16Q occ 8QAM 8QAM 8QAM QPSK occ QPSK inv inv
#        400G  400G  0  300G 300G 300G 200G  0  200G  0   0
```

**Interpretation:**
- Channel 0: Free, can use 16-QAM → 400 Gbps
- Channel 1: Free, can use 16-QAM → 400 Gbps
- Channel 2: **Occupied** → 0 Gbps (blocked by slots_state)
- Channel 3: Free, can use 8-QAM → 300 Gbps
- Channel 9: Free, but **invalid** modulation → 0 Gbps (blocked by modulation_format)
- ...

**Total Available Capacity:**
```python
np.sum(all_channels_capacity) = 400 + 400 + 300 + 300 + 300 + 200 + 200 + ...
                              = e.g., 5400 Gbps
```

**Can we serve a 1000 Gbps request?**
```python
if np.sum(all_channels_capacity) < self.current_service.bit_rate:
    # No! This path+band cannot serve the request
    continue
else:
    # Yes! Select channels using first-fit or similar algorithm
    channels = self.get_first_available_channels(all_channels_capacity)
```

---

## 5. Why Three Multiplications?

Each factor enforces a different constraint:

| Factor | Constraint | Reason |
|--------|-----------|---------|
| `path.channels_modulation_format[band_id]` | **Physical Layer** | Signal quality (GSNR) determines max modulation |
| `slots_state` | **Network State** | Other services may already be using channels |
| `self.basic_channel_capacity` | **Technology** | Base rate per symbol (e.g., 100 Gbps) |

**All three must be satisfied simultaneously** for a channel to be usable!

---

## 6. Concrete Example - Full Walkthrough

### Scenario
- **Request:** 1000 Gbps from Node 3 → Node 7
- **Path chosen:** 3 → 5 → 7 (Path index 2)
- **Band chosen:** C-band (band_id = 1)

### Step 1: Retrieve Modulation Data
```python
path = k_shortest_paths[(3, 7)][2]  # Path index 2
band_id = 1  # C-band

modulation_formats = path.channels_modulation_format[1]
# Array of 80 values for C-band channels 0-79
print(modulation_formats[:10])
# Output: [4, 4, 4, 4, 3, 3, 3, 3, 2, 2]
```

### Step 2: Check Channel Availability
```python
# Links on this path: [link_5, link_12]
slots_state = np.prod(
    self.channels_map[1][[5, 12], :],  # C-band, links 5 and 12
    axis=0
).flatten()
# Takes product along axis 0: both links must be free
print(slots_state[:10])
# Output: [1, 1, 0, 0, 1, 1, 1, 0, 1, 1]
#          ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑
#        free free occ occ free free free occ free free
```

### Step 3: Calculate Capacity
```python
basic_capacity = 100  # Gbps

all_channels_capacity = modulation_formats * slots_state * basic_capacity
#                     = [4,4,4,4,3,3,3,3,2,2]
#                     * [1,1,0,0,1,1,1,0,1,1]
#                     * 100
#                     = [400, 400, 0, 0, 300, 300, 300, 0, 200, 200]

print("Capacity per channel (Gbps):")
print(all_channels_capacity[:10])
# Output: [400. 400.   0.   0. 300. 300. 300.   0. 200. 200.]
```

### Step 4: Check Total Capacity
```python
total_capacity = np.sum(all_channels_capacity)
print(f"Total capacity: {total_capacity} Gbps")
# Output: Total capacity: 6500 Gbps

requested = 1000  # Gbps
if total_capacity >= requested:
    print("✓ This path+band CAN serve the request")
else:
    print("✗ Insufficient capacity")
# Output: ✓ This path+band CAN serve the request
```

### Step 5: Select Specific Channels
```python
def get_first_available_channels(all_channels_capacity):
    """Select contiguous channels using first-fit"""
    capacity_needed = 1000  # Gbps
    capacity_accumulated = 0
    selected_channels = []

    for channel_idx, capacity in enumerate(all_channels_capacity):
        if capacity > 0:
            selected_channels.append(channel_idx)
            capacity_accumulated += capacity
            if capacity_accumulated >= capacity_needed:
                break

    return np.array(selected_channels)

channels = get_first_available_channels(all_channels_capacity)
print(f"Selected channels: {channels}")
# Output: Selected channels: [0 1 4 5]
# Uses: 400 + 400 + 300 = 1100 Gbps (slightly over-provisioned)
```

### Step 6: Verify Feasibility
```python
def is_action_feasible(path, band_id, channels):
    # Check 1: Channels within band range
    if np.max(channels) >= 80:  # C-band has 80 channels
        return False

    # Check 2: All channels free on all links
    if np.any(self.channels_map[band_id][path.links_id, :][:, channels] == 0):
        return False

    # Check 3: Capacity sufficient (using channels_modulation_format!)
    capacity = np.sum(
        path.channels_modulation_format[band_id][channels]
        * self.basic_channel_capacity
    )
    if capacity < self.current_service.bit_rate:
        return False

    return True

feasible = is_action_feasible(path, 1, channels)
print(f"Action feasible: {feasible}")
# Output: Action feasible: True
```

### Step 7: Provision the Path
```python
# Mark channels as occupied
self.channels_map[1][np.ix_([5, 12], channels)] = 0

# Record service details
self.current_service.path = path
self.current_service.band_id = 1
self.current_service.channels = channels  # [0, 1, 4, 5]

print("✓ Service provisioned successfully!")
```

---

## 7. Where It's Used Throughout the Codebase

| File | Line | Purpose |
|------|------|---------|
| `mbeon_env.py:198` | Assignment | **Initialize** from .mat file data |
| `mbeon_env.py:200` | Assignment | **Attach** to path object |
| `DRL_RMBSA.py:171` | Calculation | **Compute capacity** for action selection |
| `DRL_RMBSA_PCA.py:71` | Calculation | Compute capacity (PCA variant) |
| `mbeon_env.py:210` | Validation | **Check feasibility** before provisioning |
| `mbeon_env.py:229-233` | Tracking | **Record modulation usage** statistics |
| `KSP_FB_FF.py:94` | Heuristic | First-fit heuristic capacity check |
| `KSP_MinMaxF.py:100` | Heuristic | Min-max fairness heuristic |
| `KSP_HCP_HMF.py:110` | Heuristic | High-capacity path heuristic |

---

## 8. Physical Interpretation

### Why Do Modulation Formats Vary Across Channels?

**Two main reasons:**

#### A. Wavelength-Dependent Path Loss
Different wavelengths (channels) experience different signal degradation:
```python
# Typical pattern for a long path:
channels_modulation_format[1]  # C-band
= [4, 4, 4, 3, 3, 3, 3, 2, 2, 2, 1, 1, 0, 0, ...]
#  ↑        ↑        ↑        ↑     ↑     ↑
# Center    Good    OK      Poor  Very  Cannot
# channels  quality         quality poor  use
```

- **Center channels** (e.g., 1540-1550 nm in C-band): Best amplifier gain → highest modulation
- **Edge channels**: Lower gain → must use simpler modulation
- **Out-of-band channels**: Cannot use (marked as 0)

#### B. Path Length and GSNR
```python
# Short path (200 km): Excellent GSNR
short_path.channels_modulation_format[1] = [6,6,6,5,5,5,4,4,...]
#                                           All high modulations possible

# Long path (1000 km): Poor GSNR
long_path.channels_modulation_format[1] = [3,3,2,2,2,1,1,0,...]
#                                          Only simple modulations work
```

### Real-World Analogy
Think of it like mobile phone signals:
- **Strong signal (high GSNR)**: Phone uses 64-QAM → fast download speed
- **Weak signal (low GSNR)**: Phone drops to QPSK → slower but reliable
- **No signal**: Cannot connect (modulation = 0)

---

## 9. Common Pitfalls & Debugging

### Pitfall 1: Forgetting the Band Index
```python
# ❌ WRONG - Missing band_id
capacity = path.channels_modulation_format * slots_state * 100
# Error: Cannot multiply list by array

# ✓ CORRECT - Must specify band
capacity = path.channels_modulation_format[band_id] * slots_state * 100
```

### Pitfall 2: Index Out of Bounds
```python
# C-band has 80 channels (indices 0-79)
channels = np.array([78, 79, 80])  # Oops, 80 is out of bounds!

# ✓ Check before accessing
if np.max(channels) >= self.bands_slots[self.bands[band_id]]:
    raise ValueError("Channel index out of bounds")
```

### Pitfall 3: Mixing Different Bands
```python
# ❌ WRONG - Using C-band modulation with L-band channels
slots_state = self.channels_map[0][path.links_id, :]  # L-band (0)
modulation = path.channels_modulation_format[1]       # C-band (1) - MISMATCH!

# ✓ CORRECT - Band indices must match
band_id = 0  # L-band
slots_state = self.channels_map[band_id][path.links_id, :]
modulation = path.channels_modulation_format[band_id]
```

### Debugging: Print Values
```python
print(f"Path: {path.node_list}")
print(f"Band: {self.bands[band_id]}")
print(f"Modulation formats: {path.channels_modulation_format[band_id][:10]}")
print(f"Slots state: {slots_state[:10]}")
print(f"Capacity: {all_channels_capacity[:10]}")
print(f"Total capacity: {np.sum(all_channels_capacity)} Gbps")
print(f"Required: {self.current_service.bit_rate} Gbps")
```

---

## 10. Summary

**`path.channels_modulation_format[band_id]`** is:

1. **A per-path, per-band array** storing maximum usable modulation format for each channel
2. **Pre-computed from physical simulations** (stored in .mat files)
3. **Used in the critical capacity calculation**:
   ```
   capacity = modulation × availability × base_rate
   ```
4. **The enforcement mechanism** for physical layer constraints
5. **Indexed by band** (0=L, 1=C, 2=S) then by channel (0-79 or 0-107)

**Key Insight:** This single data structure is what makes the RL agent **physically aware** - it can only select actions that respect the optical network's signal quality constraints!

---

## Related Documentation
- `MAT_FILES_EXPLANATION.md` - How .mat files are loaded and processed
- `DRL_RMBSA_Train.py:20-34` - Initial loading
- `mbeon_env.py:182-201` - Initialization code
- `DRL_RMBSA.py:166-180` - Runtime usage in preprocessing
