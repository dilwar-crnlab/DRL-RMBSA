#!/usr/bin/env python3
"""Script to inspect the structure and contents of .mat files"""

import numpy as np
from scipy.io import loadmat

def inspect_mat_file(filepath):
    """Inspect a .mat file and print its structure"""
    print(f"\n{'='*70}")
    print(f"FILE: {filepath}")
    print(f"{'='*70}")

    data = loadmat(filepath)

    # Remove metadata keys
    keys = [k for k in data.keys() if not k.startswith('__')]

    for key in keys:
        value = data[key]
        print(f"\nKey: '{key}'")
        print(f"  Type: {type(value)}")
        print(f"  Shape: {value.shape}")
        print(f"  Dtype: {value.dtype}")

        # Print sample data for small arrays
        if value.size < 100:
            print(f"  Data:\n{value}")
        else:
            print(f"  Data (first few elements):\n{value.flat[:20]}")

        # Additional statistics for numeric arrays
        if np.issubdtype(value.dtype, np.number):
            print(f"  Min: {np.min(value)}, Max: {np.max(value)}")

if __name__ == '__main__':
    mat_files = [
        'NSFNET_sd_pairs.mat',
        'NSFNET_ksp_node_lists.mat',
        'NSFNET_modulation_table.mat',
        'NSFNET_GSNR_table.mat'
    ]

    for mat_file in mat_files:
        try:
            inspect_mat_file(mat_file)
        except Exception as e:
            print(f"\nError reading {mat_file}: {e}")
