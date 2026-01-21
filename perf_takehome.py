"""
# Anthropic's Original Performance Engineering Take-home (Release version)

Copyright Anthropic PBC 2026. Permission is granted to modify and use, but not
to publish or redistribute your solutions so it's hard to find spoilers.

# Task

- Optimize the kernel (in KernelBuilder.build_kernel) as much as possible in the
  available time, as measured by test_kernel_cycles on a frozen separate copy
  of the simulator.

We recommend you look through problem.py next.
"""

from collections import defaultdict
import random
import unittest

from problem import (
    Engine,
    DebugInfo,
    SLOT_LIMITS,
    VLEN,
    N_CORES,
    SCRATCH_SIZE,
    Machine,
    Tree,
    Input,
    HASH_STAGES,
    reference_kernel,
    build_mem_image,
    reference_kernel2,
)

class Scheduler:
    def __init__(self):
        self.instrs = []
        self.last_write = defaultdict(lambda: -1)
        self.last_read = defaultdict(lambda: -1)
        self.slot_usage = defaultdict(int)

    def get_slot_limit(self, engine):
        return SLOT_LIMITS.get(engine, 1)

    def parse_deps(self, engine, slot):
        reads = []
        writes = []

        def add_v(l, start):
            l.extend(range(start, start + VLEN))

        if engine == "alu":
            op, dest, a1, a2 = slot
            reads.append(a1)
            reads.append(a2)
            writes.append(dest)
        elif engine == "valu":
            op = slot[0]
            if op == "vbroadcast":
                dest, src = slot[1], slot[2]
                reads.append(src)
                add_v(writes, dest)
            elif op == "multiply_add":
                dest, a, b, c = slot[1], slot[2], slot[3], slot[4]
                add_v(reads, a)
                add_v(reads, b)
                add_v(reads, c)
                add_v(writes, dest)
            else:
                dest, a1, a2 = slot[1], slot[2], slot[3]
                add_v(reads, a1)
                add_v(reads, a2)
                add_v(writes, dest)
        elif engine == "load":
            op = slot[0]
            if op == "load":
                dest, addr = slot[1], slot[2]
                reads.append(addr)
                writes.append(dest)
            elif op == "load_offset":
                dest, addr, off = slot[1], slot[2], slot[3]
                reads.append(addr + off)
                writes.append(dest + off)
            elif op == "vload":
                dest, addr = slot[1], slot[2]
                reads.append(addr)
                add_v(writes, dest)
            elif op == "const":
                dest, val = slot[1], slot[2]
                writes.append(dest)
        elif engine == "store":
            op = slot[0]
            if op == "store":
                addr, src = slot[1], slot[2]
                reads.append(addr)
                reads.append(src)
            elif op == "vstore":
                addr, src = slot[1], slot[2]
                reads.append(addr)
                add_v(reads, src)
        elif engine == "flow":
            op = slot[0]
            if op == "select":
                dest, cond, a, b = slot[1], slot[2], slot[3], slot[4]
                reads.extend([cond, a, b])
                writes.append(dest)
            elif op == "vselect":
                dest, cond, a, b = slot[1], slot[2], slot[3], slot[4]
                add_v(reads, cond)
                add_v(reads, a)
                add_v(reads, b)
                add_v(writes, dest)
            elif op == "add_imm":
                dest, a, imm = slot[1], slot[2], slot[3]
                reads.append(a)
                writes.append(dest)
            elif op == "cond_jump":
                cond, addr = slot[1], slot[2]
                reads.append(cond)
            elif op == "cond_jump_rel":
                cond, off = slot[1], slot[2]
                reads.append(cond)
            elif op == "jump_indirect":
                addr = slot[1]
                reads.append(addr)
            elif op == "trace_write":
                val = slot[1]
                reads.append(val)
            elif op == "coreid":
                dest = slot[1]
                writes.append(dest)
        elif engine == "debug":
             op = slot[0]
             if op == "compare":
                 loc, key = slot[1], slot[2]
                 reads.append(loc)
             elif op == "vcompare":
                 loc, keys = slot[1], slot[2]
                 add_v(reads, loc)

        return reads, writes

    def add(self, engine, slot):
        reads, writes = self.parse_deps(engine, slot)
        start_cycle = 0
        for r in reads:
            if self.last_write[r] != -1:
                start_cycle = max(start_cycle, self.last_write[r] + 1)
        for r in writes:
            if self.last_read[r] != -1:
                start_cycle = max(start_cycle, self.last_read[r])
        for r in writes:
            if self.last_write[r] != -1:
                start_cycle = max(start_cycle, self.last_write[r] + 1)

        limit = self.get_slot_limit(engine)
        cycle = start_cycle
        while True:
            if self.slot_usage[(cycle, engine)] < limit:
                break
            cycle += 1

        self.slot_usage[(cycle, engine)] += 1
        for r in reads:
            self.last_read[r] = max(self.last_read[r], cycle)
        for r in writes:
            self.last_write[r] = cycle

        self.instrs.append((cycle, engine, slot))

    def build(self):
        self.instrs.sort(key=lambda x: x[0])
        if not self.instrs:
            return []
        max_cycle = self.instrs[-1][0]
        res = []
        for c in range(max_cycle + 1):
            bundle = {}
            for cycle, engine, slot in self.instrs:
                if cycle == c:
                    if engine not in bundle:
                        bundle[engine] = []
                    bundle[engine].append(slot)
            res.append(bundle)
        return res

class KernelBuilder:
    def __init__(self):
        self.scheduler = Scheduler()
        self.instrs = []
        self.scratch = {}
        self.scratch_debug = {}
        self.scratch_ptr = 0
        self.const_map = {}
        self.const_vec_map = {}

    def debug_info(self):
        return DebugInfo(scratch_map=self.scratch_debug)

    def add(self, engine, slot):
        self.scheduler.add(engine, slot)

    def finalize(self):
        self.instrs.extend(self.scheduler.build())

    def alloc_scratch(self, name=None, length=1):
        addr = self.scratch_ptr
        if name is not None:
            self.scratch[name] = addr
            self.scratch_debug[addr] = (name, length)
        self.scratch_ptr += length
        assert self.scratch_ptr <= SCRATCH_SIZE, "Out of scratch space"
        return addr

    def scratch_const(self, val, name=None):
        if val not in self.const_map:
            addr = self.alloc_scratch(name)
            self.add("load", ("const", addr, val))
            self.const_map[val] = addr
        return self.const_map[val]

    def scratch_const_vec(self, val, name=None):
        key = f"vec_{val}"
        if key not in self.const_vec_map:
            addr = self.alloc_scratch(name, VLEN)
            s_addr = self.scratch_const(val)
            self.add("valu", ("vbroadcast", addr, s_addr))
            self.const_vec_map[key] = addr
        return self.const_vec_map[key]

    def build_hash_vec(self, val_hash_addr, tmp1_vec, tmp2_vec, round, i):
        # Optimized Hash using multiply_add for stages 0, 2, 4
        stages = HASH_STAGES

        # Stage 0: * 4097 + val1
        val1 = stages[0][1]
        c4097 = self.scratch_const_vec(4097)
        c_val1 = self.scratch_const_vec(val1)
        self.add("valu", ("multiply_add", val_hash_addr, val_hash_addr, c4097, c_val1))
        keys = tuple((round, i + k, "hash_stage", 0) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

        # Stage 1: Standard
        val1 = stages[1][1]
        c_val1 = self.scratch_const_vec(val1)
        c_19 = self.scratch_const_vec(19)
        self.add("valu", ("^", tmp1_vec, val_hash_addr, c_val1))
        self.add("valu", (">>", tmp2_vec, val_hash_addr, c_19))
        self.add("valu", ("^", val_hash_addr, tmp1_vec, tmp2_vec))
        keys = tuple((round, i + k, "hash_stage", 1) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

        # Stage 2: * 33 + val1
        val1 = stages[2][1]
        c33 = self.scratch_const_vec(33)
        c_val1 = self.scratch_const_vec(val1)
        self.add("valu", ("multiply_add", val_hash_addr, val_hash_addr, c33, c_val1))
        keys = tuple((round, i + k, "hash_stage", 2) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

        # Stage 3: Standard
        val1 = stages[3][1]
        c_val1 = self.scratch_const_vec(val1)
        c_9 = self.scratch_const_vec(9)
        self.add("valu", ("+", tmp1_vec, val_hash_addr, c_val1))
        self.add("valu", ("<<", tmp2_vec, val_hash_addr, c_9))
        self.add("valu", ("^", val_hash_addr, tmp1_vec, tmp2_vec))
        keys = tuple((round, i + k, "hash_stage", 3) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

        # Stage 4: * 9 + val1
        val1 = stages[4][1]
        c9 = self.scratch_const_vec(9)
        c_val1 = self.scratch_const_vec(val1)
        self.add("valu", ("multiply_add", val_hash_addr, val_hash_addr, c9, c_val1))
        keys = tuple((round, i + k, "hash_stage", 4) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

        # Stage 5: Standard
        val1 = stages[5][1]
        c_val1 = self.scratch_const_vec(val1)
        c_16 = self.scratch_const_vec(16)
        self.add("valu", ("^", tmp1_vec, val_hash_addr, c_val1))
        self.add("valu", (">>", tmp2_vec, val_hash_addr, c_16))
        self.add("valu", ("^", val_hash_addr, tmp1_vec, tmp2_vec))
        keys = tuple((round, i + k, "hash_stage", 5) for k in range(VLEN))
        self.add("debug", ("vcompare", val_hash_addr, keys))

    def build_kernel(
        self, forest_height: int, n_nodes: int, batch_size: int, rounds: int
    ):
        init_vars = [
            "rounds", "n_nodes", "batch_size", "forest_height",
            "forest_values_p", "inp_indices_p", "inp_values_p",
        ]
        tmp_scalar = self.alloc_scratch("tmp_scalar", 1)
        for v in init_vars:
            self.alloc_scratch(v, 1)
        for i, v in enumerate(init_vars):
            self.add("load", ("const", tmp_scalar, i))
            self.add("load", ("load", self.scratch[v], tmp_scalar))

        zero_vec = self.scratch_const_vec(0)
        one_vec = self.scratch_const_vec(1)
        two_vec = self.scratch_const_vec(2)
        n_nodes_vec = self.scratch_const_vec(n_nodes)

        inp_indices_p = self.scratch["inp_indices_p"]
        inp_values_p = self.scratch["inp_values_p"]
        forest_values_p = self.scratch["forest_values_p"]

        self.add("flow", ("pause",))
        self.add("debug", ("comment", "Starting loop"))

        num_vecs = batch_size // VLEN
        idx_vecs = [self.alloc_scratch(f"idx_{k}", VLEN) for k in range(num_vecs)]
        val_vecs = [self.alloc_scratch(f"val_{k}", VLEN) for k in range(num_vecs)]

        pool_size = 16
        node_val_vecs = [self.alloc_scratch(f"node_val_{k}", VLEN) for k in range(pool_size)]
        tmp1_vecs = [self.alloc_scratch(f"tmp1_{k}", VLEN) for k in range(pool_size)]
        tmp2_vecs = [self.alloc_scratch(f"tmp2_{k}", VLEN) for k in range(pool_size)]
        addr_base_vecs = [self.alloc_scratch(f"addr_base_{k}", VLEN) for k in range(pool_size)]
        addr_vecs = [self.alloc_scratch(f"addr_{k}", VLEN) for k in range(pool_size)]
        tmp_scalar_addrs = [self.alloc_scratch(f"tmp_scalar_addr_{k}", 1) for k in range(pool_size)]

        # Cached nodes for rounds 0-2
        cached_nodes = [self.alloc_scratch(f"cache_{k}", VLEN) for k in range(7)]

        # --- Hoisted Loads ---
        for k in range(num_vecs):
            i = k * VLEN
            i_const = self.scratch_const(i)
            t_idx = k % pool_size
            tmp_scalar_addr = tmp_scalar_addrs[t_idx]

            self.add("alu", ("+", tmp_scalar_addr, inp_indices_p, i_const))
            self.add("load", ("vload", idx_vecs[k], tmp_scalar_addr))

            self.add("alu", ("+", tmp_scalar_addr, inp_values_p, i_const))
            self.add("load", ("vload", val_vecs[k], tmp_scalar_addr))

        # --- Main Round Loop ---
        for round in range(rounds):
            # Pre-load cached nodes for early rounds
            if round <= 2:
                # Calculate start index of this level: 2^round - 1
                start_idx = (1 << round) - 1
                count = (1 << round)
                # Load them
                for c in range(count):
                    # node_val = mem[forest_values_p + start_idx + c]
                    # We need to load it. scalar load -> broadcast.
                    # Use tmp_scalar_addr from pool (0)
                    tmp_scalar_addr = tmp_scalar_addrs[0]
                    idx_const = self.scratch_const(start_idx + c)
                    self.add("alu", ("+", tmp_scalar_addr, forest_values_p, idx_const))
                    # Use cached_nodes register. Map: Round 0 -> 0. Round 1 -> 1,2. Round 2 -> 3,4,5,6.
                    cache_idx = start_idx + c
                    # cache_idx is absolute index.
                    # Round 0: 0.
                    # Round 1: 1, 2.
                    # Round 2: 3, 4, 5, 6.
                    # Total 0-6. fits in 7.
                    # Load from memory to lane 0
                    self.add("load", ("load", cached_nodes[cache_idx], tmp_scalar_addr))
                    # Broadcast to full vector
                    self.add("valu", ("vbroadcast", cached_nodes[cache_idx], cached_nodes[cache_idx]))

            for k in range(num_vecs):
                i = k * VLEN
                t_idx = k % pool_size

                idx_vec = idx_vecs[k]
                val_vec = val_vecs[k]
                node_val_vec = node_val_vecs[t_idx]
                tmp1_vec = tmp1_vecs[t_idx]
                tmp2_vec = tmp2_vecs[t_idx]
                addr_base_vec = addr_base_vecs[t_idx]
                addr_vec = addr_vecs[t_idx]

                keys = tuple((round, i + x, "idx") for x in range(VLEN))
                self.add("debug", ("vcompare", idx_vec, keys))
                keys = tuple((round, i + x, "val") for x in range(VLEN))
                self.add("debug", ("vcompare", val_vec, keys))

                # Gather Node Val
                if round == 0:
                    # Select 0
                    self.add("valu", ("vbroadcast", node_val_vec, self.scratch_const(0))) # Just copy?
                    # No, need cached_nodes[0].
                    # Copy: valu + dest, src, zero
                    self.add("valu", ("+", node_val_vec, cached_nodes[0], zero_vec))
                elif round == 1:
                    # Select from 1, 2 based on offset = idx - 1.
                    # offset = idx & 1 ?
                    # Indices are 1, 2.
                    # 1: 01. 2: 10.
                    # offset = idx - 1.
                    # 1-1=0. 2-1=1.
                    # vselect(offset, v2, v1)
                    # offset = idx - 1
                    self.add("valu", ("-", tmp1_vec, idx_vec, one_vec))
                    self.add("flow", ("vselect", node_val_vec, tmp1_vec, cached_nodes[2], cached_nodes[1]))
                elif round == 2:
                    # Select from 3,4,5,6 based on offset = idx - 3.
                    # offset in 0..3
                    self.add("valu", ("-", tmp1_vec, idx_vec, self.scratch_const_vec(3)))
                    # mask1 = offset & 1
                    self.add("valu", ("&", tmp2_vec, tmp1_vec, one_vec))
                    # low = vselect(mask1, v4, v3)
                    self.add("flow", ("vselect", addr_base_vec, tmp2_vec, cached_nodes[4], cached_nodes[3]))
                    # high = vselect(mask1, v6, v5)
                    self.add("flow", ("vselect", addr_vec, tmp2_vec, cached_nodes[6], cached_nodes[5]))
                    # mask2 = offset & 2
                    self.add("valu", ("&", tmp2_vec, tmp1_vec, two_vec))
                    # res = vselect(mask2, high, low)
                    self.add("flow", ("vselect", node_val_vec, tmp2_vec, addr_vec, addr_base_vec))
                else:
                    # Standard Gather
                    self.add("valu", ("vbroadcast", addr_base_vec, forest_values_p))
                    self.add("valu", ("+", addr_vec, addr_base_vec, idx_vec))
                    for x in range(VLEN):
                        self.add("load", ("load", node_val_vec + x, addr_vec + x))

                keys = tuple((round, i + x, "node_val") for x in range(VLEN))
                self.add("debug", ("vcompare", node_val_vec, keys))

                # Hash
                self.add("valu", ("^", val_vec, val_vec, node_val_vec))
                self.build_hash_vec(val_vec, tmp1_vec, tmp2_vec, round, i)

                keys = tuple((round, i + x, "hashed_val") for x in range(VLEN))
                self.add("debug", ("vcompare", val_vec, keys))

                # Update
                self.add("valu", ("&", tmp1_vec, val_vec, one_vec))
                self.add("valu", ("*", idx_vec, idx_vec, two_vec))
                self.add("valu", ("+", idx_vec, idx_vec, one_vec))
                self.add("valu", ("+", idx_vec, idx_vec, tmp1_vec))

                keys = tuple((round, i + x, "next_idx") for x in range(VLEN))
                self.add("debug", ("vcompare", idx_vec, keys))

                # Wrap
                self.add("valu", ("<", tmp1_vec, idx_vec, n_nodes_vec))
                self.add("flow", ("vselect", idx_vec, tmp1_vec, idx_vec, zero_vec))

                keys = tuple((round, i + x, "wrapped_idx") for x in range(VLEN))
                self.add("debug", ("vcompare", idx_vec, keys))

        # --- Hoisted Stores ---
        for k in range(num_vecs):
            i = k * VLEN
            i_const = self.scratch_const(i)
            t_idx = k % pool_size
            tmp_scalar_addr = tmp_scalar_addrs[t_idx]

            self.add("alu", ("+", tmp_scalar_addr, inp_indices_p, i_const))
            self.add("store", ("vstore", tmp_scalar_addr, idx_vecs[k]))

            self.add("alu", ("+", tmp_scalar_addr, inp_values_p, i_const))
            self.add("store", ("vstore", tmp_scalar_addr, val_vecs[k]))

        self.finalize()
        self.instrs.append({"flow": [("pause",)]})

BASELINE = 147734

def do_kernel_test(
    forest_height: int,
    rounds: int,
    batch_size: int,
    seed: int = 123,
    trace: bool = False,
    prints: bool = False,
):
    print(f"{forest_height=}, {rounds=}, {batch_size=}")
    random.seed(seed)
    forest = Tree.generate(forest_height)
    inp = Input.generate(forest, batch_size, rounds)
    mem = build_mem_image(forest, inp)

    kb = KernelBuilder()
    kb.build_kernel(forest.height, len(forest.values), len(inp.indices), rounds)
    # print(kb.instrs)

    value_trace = {}
    machine = Machine(
        mem,
        kb.instrs,
        kb.debug_info(),
        n_cores=N_CORES,
        value_trace=value_trace,
        trace=trace,
    )
    machine.prints = prints
    for i, ref_mem in enumerate(reference_kernel2(mem, value_trace)):
        machine.run()
        inp_values_p = ref_mem[6]
        if prints:
            print(machine.mem[inp_values_p : inp_values_p + len(inp.values)])
            print(ref_mem[inp_values_p : inp_values_p + len(inp.values)])
        assert (
            machine.mem[inp_values_p : inp_values_p + len(inp.values)]
            == ref_mem[inp_values_p : inp_values_p + len(inp.values)]
        ), f"Incorrect result on round {i}"
        inp_indices_p = ref_mem[5]
        if prints:
            print(machine.mem[inp_indices_p : inp_indices_p + len(inp.indices)])
            print(ref_mem[inp_indices_p : inp_indices_p + len(inp.indices)])

    print("CYCLES: ", machine.cycle)
    print("Speedup over baseline: ", BASELINE / machine.cycle)
    return machine.cycle


class Tests(unittest.TestCase):
    def test_ref_kernels(self):
        random.seed(123)
        for i in range(10):
            f = Tree.generate(4)
            inp = Input.generate(f, 10, 6)
            mem = build_mem_image(f, inp)
            reference_kernel(f, inp)
            for _ in reference_kernel2(mem, {}):
                pass
            assert inp.indices == mem[mem[5] : mem[5] + len(inp.indices)]
            assert inp.values == mem[mem[6] : mem[6] + len(inp.values)]

    def test_kernel_trace(self):
        do_kernel_test(10, 16, 256, trace=True, prints=False)

    def test_kernel_cycles(self):
        do_kernel_test(10, 16, 256)

if __name__ == "__main__":
    unittest.main()
