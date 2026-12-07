"""
Preliminary blood group compatibility rules per component.
IMPORTANT: Preliminary discovery filter only. Qualified medical professionals
and blood banks determine final compatibility via laboratory cross-matching.
"""

from typing import Dict, List

# Recipient blood group -> compatible donor blood groups for Whole Blood / Packed RBCs
RBC_COMPATIBILITY: Dict[str, List[str]] = {
    "O-": ["O-"],
    "O+": ["O+", "O-"],
    "A-": ["A-", "O-"],
    "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"],
    "B+": ["B+", "B-", "O+", "O-"],
    "AB-": ["AB-", "A-", "B-", "O-"],
    "AB+": ["AB+", "AB-", "A+", "A-", "B+", "B-", "O+", "O-"],
}

# Recipient blood group -> compatible donor blood groups for Plasma (inverse ABO rule)
PLASMA_COMPATIBILITY: Dict[str, List[str]] = {
    "O-": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
    "O+": ["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"],
    "A-": ["A-", "A+", "AB-", "AB+"],
    "A+": ["A-", "A+", "AB-", "AB+"],
    "B-": ["B-", "B+", "AB-", "AB+"],
    "B+": ["B-", "B+", "AB-", "AB+"],
    "AB-": ["AB-", "AB+"],
    "AB+": ["AB-", "AB+"],
}

# Platelets preliminary rule (group-identical preferred, plus AB/O alternatives under blood bank guidance)
PLATELET_COMPATIBILITY: Dict[str, List[str]] = {
    "O-": ["O-", "A-", "B-", "AB-"],
    "O+": ["O+", "O-", "A+", "B+", "AB+"],
    "A-": ["A-", "AB-"],
    "A+": ["A+", "A-", "AB+", "AB-"],
    "B-": ["B-", "AB-"],
    "B+": ["B+", "B-", "AB+", "AB-"],
    "AB-": ["AB-"],
    "AB+": ["AB+", "AB-"],
}


def get_compatible_donor_groups(recipient_group: str, component: str = "Whole Blood / RBC") -> List[str]:
    """
    Return preliminary list of compatible donor blood groups for the requested
    recipient blood group and blood component.
    """
    if component == "Plasma":
        return list(PLASMA_COMPATIBILITY.get(recipient_group, [recipient_group]))
    if component == "Platelets":
        return list(PLATELET_COMPATIBILITY.get(recipient_group, [recipient_group]))
    return list(RBC_COMPATIBILITY.get(recipient_group, [recipient_group]))


def is_preliminary_compatible(donor_group: str, recipient_group: str, component: str = "Whole Blood / RBC") -> bool:
    """Check whether a donor blood group passes preliminary component compatibility."""
    return donor_group in get_compatible_donor_groups(recipient_group, component)
