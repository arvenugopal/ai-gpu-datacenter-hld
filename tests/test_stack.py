"""Software stack rules (KSA-DES-007 section 5)."""

import copy

from aidc import stack


def test_stack_checks_pass(root):
    failed = [(n, d) for n, ok, d in stack.stack_checks(root) if not ok]
    assert not failed, failed


def test_r580_fallback_fails_the_support_window(root):
    m = stack.load(root)
    ok, detail = stack.branch_support(m["driver"]["fallback"], m["planning"])
    assert not ok, detail
    ok, _ = stack.branch_support(m["driver"], m["planning"])
    assert ok


def test_containers_need_r620_not_r580(root):
    m = stack.load(root)
    r580 = copy.deepcopy(m["driver"]["fallback"])
    results = {n: ok for n, ok, _ in stack.container_cuda(r580, m["containers"])}
    assert results["cuda pytorch"] is False
    assert results["cuda nemo"] is False
    assert all(ok for _, ok, _ in stack.container_cuda(m["driver"], m["containers"]))


def test_renamed_dcgm_names_are_caught():
    m = {"DCGM_FI_DEV_GPU_UTIL": "DCGM_FI_DEV_GPU_UTIL_RATIO"}
    labels = {"Hostname": "hostname"}
    assert stack.find_renamed("avg(DCGM_FI_DEV_GPU_UTIL)", m, labels) == ["DCGM_FI_DEV_GPU_UTIL"]
    assert stack.find_renamed("avg(DCGM_FI_DEV_GPU_UTIL_RATIO)", m, labels) == []
    assert stack.find_renamed("count by (Hostname) (x)", m, labels) == ["label Hostname"]
    assert stack.find_renamed("count by (hostname) (x)", m, labels) == []


def test_nccl_env_matches_the_lld_rails(root):
    m = stack.load(root)
    env = stack.parse_env((root / m["nccl"]["env_file"]).read_text())
    assert stack.hca_list(env["NCCL_IB_HCA"]) == stack.rail_hcas()
    assert "mlx5_0" not in env["NCCL_IB_HCA"]


def test_support_window_arithmetic():
    assert stack.months_between("2027-09", "2029-09") == 24
    assert stack.months_between("2027-09", "2028-06") == 9
