#!/usr/bin/env python3
"""Script to explore NSFNET topology structure"""

import pickle
import numpy as np
from scipy.io import loadmat

# Load topology
with open('NSFNET_5-paths_6-modulations.h5', 'rb') as f:
    topology = pickle.load(f)

print("="*70)
print("TOPOLOGY OVERVIEW")
print("="*70)
print(f"Type: {type(topology)}")
print(f"Number of nodes: {topology.number_of_nodes()}")
print(f"Number of edges: {topology.number_of_edges()}")
print(f"\nGraph attributes:")
for key, value in topology.graph.items():
    if key != 'ksp':  # Skip ksp as it's huge
        print(f"  {key}: {value}")

print("\n" + "="*70)
print("NODES")
print("="*70)
print(f"Nodes: {list(topology.nodes())}")
for node in list(topology.nodes())[:5]:
    print(f"\nNode {node} attributes:")
    for key, value in topology.nodes[node].items():
        print(f"  {key}: {value}")

print("\n" + "="*70)
print("EDGES")
print("="*70)
print(f"Number of edges: {topology.number_of_edges()}")
for i, (u, v, data) in enumerate(list(topology.edges(data=True))[:5]):
    print(f"\nEdge {i}: {u} -> {v}")
    for key, value in data.items():
        print(f"  {key}: {value}")

print("\n" + "="*70)
print("K-SHORTEST PATHS STRUCTURE")
print("="*70)
ksp = topology.graph['ksp']
print(f"Type: {type(ksp)}")
print(f"Number of S-D pairs: {len(ksp)}")
print(f"First 5 S-D pairs:")
for i, (sd_pair, paths) in enumerate(list(ksp.items())[:5]):
    print(f"\n  S-D Pair {i}: {sd_pair}")
    print(f"  Number of paths: {len(paths)}")
    for j, path in enumerate(paths[:2]):  # Show first 2 paths
        print(f"    Path {j}: {path.node_list if hasattr(path, 'node_list') else path}")

print("\n" + "="*70)
print("LOADING .MAT FILES")
print("="*70)

sd_pairs = loadmat('NSFNET_sd_pairs.mat')['sd_pairs']
print(f"\nsd_pairs shape: {sd_pairs.shape}")
print(f"First 10 S-D pairs:\n{sd_pairs[:10]}")

ksp_node_lists = loadmat('NSFNET_ksp_node_lists.mat')['node_lists']
print(f"\nksp_node_lists shape: {ksp_node_lists.shape}")
print(f"ksp_node_lists type: {type(ksp_node_lists)}")

modulation_table = loadmat('NSFNET_modulation_table.mat')['modulation_table']
print(f"\nmodulation_table shape (original): {modulation_table.shape}")

GSNR_table = loadmat('NSFNET_GSNR_table.mat')['GSNR_table']
print(f"GSNR_table shape (original): {GSNR_table.shape}")

print("\n" + "="*70)
print("MAPPING VERIFICATION")
print("="*70)

# Check if first S-D pair in .mat matches topology
first_sd_pair = tuple(sd_pairs[0])
print(f"\nFirst S-D pair from .mat: {first_sd_pair}")
print(f"Exists in topology ksp: {first_sd_pair in ksp}")

if first_sd_pair in ksp:
    print(f"Number of paths in topology: {len(ksp[first_sd_pair])}")
    print("Paths in topology:")
    for i, path in enumerate(ksp[first_sd_pair]):
        print(f"  Path {i}: {path.node_list}")
