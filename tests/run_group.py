"""Select branch tests from the same discovery tree used for release coverage."""

import sys
import unittest
from pathlib import Path


def group_for(test_id):
    module, _, method = test_id.split(".")[-3:]
    if module == "test_reliability" and method.startswith(
        ("test_three_processes_", "test_five_simultaneous_", "test_8k_square_", "test_twenty_item_")
    ):
        return "release"
    if module in {"test_upgrade", "test_delivery", "test_integration"} or any(
        marker in method for marker in ("stdio", "_junction_", "_symlink_", "_real_current_user_")
    ):
        return "integration"
    if module == "test_distribution":
        if method.startswith(
            (
                "test_installer_",
                "test_verify_only_",
                "test_release_checksums_",
                "test_repository_",
                "test_ignore_",
            )
        ):
            return "integration"
        return "unit"
    if module == "test_config" or ".ResolutionTests." in test_id or module.startswith("test_unit"):
        return "unit"
    return "component"


def cases(suite):
    for case in suite:
        if isinstance(case, unittest.TestSuite):
            yield from cases(case)
        else:
            yield case


def main(group):
    loader = unittest.TestLoader()
    suite = loader.discover(str(Path(__file__).resolve().parent))
    if loader.errors:
        raise SystemExit("\n".join(loader.errors))
    selected = unittest.TestSuite(case for case in cases(suite) if group_for(case.id()) == group)
    if not selected.countTestCases():
        raise SystemExit(f"No tests selected for {group}")
    result = unittest.TextTestRunner(verbosity=2).run(selected)
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main(sys.argv[1])
