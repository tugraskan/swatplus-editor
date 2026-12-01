import ntpath
import re


def is_62_0_1_or_older(swat_version, swat_executable=None):
    """Identify released model versions through 62.0.1."""
    binary_name = ntpath.basename(swat_executable or '')
    versioned_binary = re.match(r'^swatplus-(\d+\.\d+\.\d+)-(?:ifx|ifo|gnu)-', binary_name, re.IGNORECASE)
    label = versioned_binary.group(1) if versioned_binary else (swat_version or '').strip()
    match = re.fullmatch(r'(?:rev\.\s*)?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\s+\([^()]+\))?', label, re.IGNORECASE)
    if not match:
        return False
    return tuple(int(part or 0) for part in match.groups()) <= (62, 0, 1)
