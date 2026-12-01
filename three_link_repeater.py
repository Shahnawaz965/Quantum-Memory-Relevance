import csv
from pathlib import Path

from sequence.kernel.timeline import Timeline
from sequence.topology.node import QuantumRouter, BSMNode
from sequence.components.optical_channel import (
    QuantumChannel,
    ClassicalChannel,
)

# ============================================================
# CONFIGURATION
# ============================================================

OUTPUT_DIR = Path(__file__).resolve().parent / "results" / "sequenc_three_link"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ROUTER_NAMES = ["Alice", "R1", "R2", "Bob"]
BSM_NAMES = ["M1", "M2", "M3"]

MEMORY_SIZE = 2
RAW_FIDELITY = 0.95
TARGET_FIDELITY = 0.80
COHERENCE_TIME = 10             # seconds

START_TIME = int(0.1e12)        # picoseconds
END_TIME = int(10e12)           # picoseconds

QUANTUM_DISTANCE = 1e3          # metres
QUANTUM_ATTENUATION = 0
CLASSICAL_DELAY = 1e3           # picoseconds

# ============================================================
# TIMELINE AND ROUTERS
# ============================================================

timeline = Timeline()

routers = {}

for index, name in enumerate(ROUTER_NAMES):
    router = QuantumRouter(
        name,
        timeline,
        memo_size=MEMORY_SIZE
    )

    router.set_seed(index + 1)

    memory_array = router.components[router.memo_arr_name]
    memory_array.update_memory_params(
        "coherence_time", COHERENCE_TIME
    )
    memory_array.update_memory_params(
        "raw_fidelity", RAW_FIDELITY
    )

    routers[name] = router

# ============================================================
# BSM NODES
# ============================================================

bsm_nodes = {}

for index, name in enumerate(BSM_NAMES):
    left_router = ROUTER_NAMES[index]
    right_router = ROUTER_NAMES[index + 1]

    bsm = BSMNode(
        name,
        timeline,
        [left_router, right_router]
    )

    bsm.set_seed(index + 10)
    bsm_nodes[name] = bsm

    # Register the BSM node at both adjacent routers.
    routers[left_router].add_bsm_node(name, right_router)
    routers[right_router].add_bsm_node(name, left_router)

# ============================================================
# QUANTUM CHANNELS
# ============================================================

for index, bsm_name in enumerate(BSM_NAMES):
    left_router = ROUTER_NAMES[index]
    right_router = ROUTER_NAMES[index + 1]

    for router_name in [left_router, right_router]:
        channel_name = f"QC_{router_name}_{bsm_name}"

        channel = QuantumChannel(
            channel_name,
            timeline,
            QUANTUM_ATTENUATION,
            QUANTUM_DISTANCE
        )

        channel.set_ends(
            routers[router_name],
            bsm_name
        )

# ============================================================
# CLASSICAL CHANNELS
# ============================================================

all_nodes = list(routers.values()) + list(bsm_nodes.values())

for source in all_nodes:
    for destination in all_nodes:
        if source.name == destination.name:
            continue

        channel_name = f"CC_{source.name}_{destination.name}"

        channel = ClassicalChannel(
            channel_name,
            timeline,
            1e3,
            delay=CLASSICAL_DELAY
        )

        channel.set_ends(source, destination.name)

# ============================================================
# STATIC ROUTING
# ============================================================

forwarding_tables = {
    "Alice": {
        "R1": "R1",
        "R2": "R1",
        "Bob": "R1",
    },
    "R1": {
        "Alice": "Alice",
        "R2": "R2",
        "Bob": "R2",
    },
    "R2": {
        "Alice": "R1",
        "R1": "R1",
        "Bob": "Bob",
    },
    "Bob": {
        "Alice": "R2",
        "R1": "R2",
        "R2": "R2",
    },
}

for name, table in forwarding_tables.items():
    routers[name].network_manager.set_forwarding_table(table)

# ============================================================
# INITIALISE AND SUBMIT REQUEST
# ============================================================

print("=" * 65)
print("THREE-LINK QUANTUM REPEATER NETWORK")
print("=" * 65)

print("Routers:", " -> ".join(ROUTER_NAMES))
print("BSM nodes:", ", ".join(BSM_NAMES))
print("Memory per router:", MEMORY_SIZE)
print("Raw fidelity:", RAW_FIDELITY)
print("Target fidelity:", TARGET_FIDELITY)

timeline.init()

print("\nSubmitting Alice-to-Bob entanglement request...")

routers["Alice"].network_manager.request(
    responder="Bob",
    start_time=START_TIME,
    end_time=END_TIME,
    memory_size=1,
    target_fidelity=TARGET_FIDELITY,
    entanglement_number=1,
    identity=1,
)

timeline.run()

# ============================================================
# COLLECT END-TO-END RESULTS
# ============================================================

alice_info = routers["Alice"].resource_manager.memory_manager[0]
bob_info = routers["Bob"].resource_manager.memory_manager[0]

alice_connected = (
    alice_info.state in ("ENTANGLED", "PURIFIED")
    and alice_info.remote_node == "Bob"
)

bob_connected = (
    bob_info.state in ("ENTANGLED", "PURIFIED")
    and bob_info.remote_node == "Alice"
)

success = alice_connected and bob_connected

if success:
    final_fidelity = min(
        alice_info.fidelity,
        bob_info.fidelity
    )
    entangle_time = alice_info.entangle_time
else:
    final_fidelity = 0.0
    entangle_time = -1

print("\n" + "=" * 65)
print("SIMULATION RESULTS")
print("=" * 65)

print("Alice memory state:", alice_info.state)
print("Alice remote node:", alice_info.remote_node)
print("Alice fidelity:", alice_info.fidelity)

print("\nBob memory state:", bob_info.state)
print("Bob remote node:", bob_info.remote_node)
print("Bob fidelity:", bob_info.fidelity)

print("\nEnd-to-end entanglement:", "SUCCESS" if success else "NOT CONFIRMED")
print("End-to-end fidelity:", final_fidelity)
print("Entanglement time (ps):", entangle_time)

# ============================================================
# SAVE CSV
# ============================================================

csv_path = OUTPUT_DIR / "three_link_baseline.csv"

with csv_path.open("w", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "routers",
            "bsm_nodes",
            "memory_size",
            "raw_fidelity",
            "target_fidelity",
            "coherence_time_seconds",
            "success",
            "alice_state",
            "bob_state",
            "alice_remote",
            "bob_remote",
            "final_fidelity",
            "entangle_time_ps",
        ],
    )

    writer.writeheader()

    writer.writerow({
        "routers": len(ROUTER_NAMES),
        "bsm_nodes": len(BSM_NAMES),
        "memory_size": MEMORY_SIZE,
        "raw_fidelity": RAW_FIDELITY,
        "target_fidelity": TARGET_FIDELITY,
        "coherence_time_seconds": COHERENCE_TIME,
        "success": success,
        "alice_state": alice_info.state,
        "bob_state": bob_info.state,
        "alice_remote": alice_info.remote_node,
        "bob_remote": bob_info.remote_node,
        "final_fidelity": final_fidelity,
        "entangle_time_ps": entangle_time,
    })

print("\nCSV saved to:", csv_path)
print("=" * 65)
