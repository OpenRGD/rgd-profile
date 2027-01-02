"""PROFILE-01D: reusable preferences, never cloning identity or robot body."""
import base64
import binascii

from .domain_fields import ASPIRATIONS, ORCHESTRA, SOCIAL, editable_fields, field_value, parsed, valid_value
from .workspace import MANIFEST, MAX_ARCHIVE, Workspace, read_archive

MAX_TEMPLATE_REQUEST = ((MAX_ARCHIVE + 2) // 3) * 4 + 131072

# Illustrative editor starting points, not normative defaults or abilities.
PRESETS = {
    "research": ("Research & exploration", "Favor alternatives and long-term inquiry.", {
        "divergent_thinking_weight_float": 0.75, "long_term_aspiration_weight_float": 0.85,
        "aspiration_pursuit_weight_float": 0.8, "narrative_engine_weight_float": 0.7}),
    "focused": ("Focused work", "Favor task completion and economy over exploration.", {
        "task_success_weight_float": 0.9, "energy_saving_weight_float": 0.7,
        "divergent_thinking_weight_float": 0.25}),
    "collaboration": ("Social collaboration", "Favor empathetic and narrative reasoning.", {
        "empathy_model_weight_float": 0.85, "narrative_engine_weight_float": 0.75,
        "task_success_weight_float": 0.65}),
}


class TemplateError(ValueError):
    pass


def template_catalog():
    return [{"id": key, "label": label, "description": desc, "fields_count": len(values)}
            for key, (label, desc, values) in PRESETS.items()]


def donor_bytes(encoded, maximum):
    if (type(maximum) is not int or maximum <= 0 or not isinstance(encoded, str)
            or not 0 < len(encoded) <= ((maximum + 2) // 3) * 4):
        raise TemplateError("Template archive exceeds the available size limit.")
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise TemplateError("Template archive encoding is invalid.") from None
    if not 0 < len(raw) <= maximum:
        raise TemplateError("Template archive exceeds the available size limit.")
    return raw


def standard_version(files):
    doc, _ = parsed(files, MANIFEST)
    meta = doc.get("meta_group")
    version = meta.get("rgd_standard_version_semver_str") if isinstance(meta, dict) else None
    return version if isinstance(version, str) and 0 < len(version) <= 64 else None


def slots(files, policy):
    """Match existing semantic keys, not editor indexes or labels."""
    result = {}
    aspirations, _ = parsed(files, ASPIRATIONS)
    for key, field in policy.items():
        path = field.path
        if field.group == "identity":
            continue
        if field.file == SOCIAL and field.group == "communication":
            slot = (SOCIAL, field.kind, *path)
        elif field.file == ORCHESTRA and field.group == "orchestra":
            # The existing policy admits only the unique default profile.
            slot = (ORCHESTRA, field.kind, "default", *path[2:])
        elif field.file == ASPIRATIONS and field.group == "mission":
            if path[0] == "core_aspirations_list":
                item = aspirations["core_aspirations_list"][path[1]]
                slot = (ASPIRATIONS, field.kind, "aspiration",
                        item["aspiration_id_str"], item["satisfaction_metric_str"], path[-1])
            elif path[0] == "learning_goals_map":
                item = aspirations["learning_goals_map"][path[1]]
                slot = (ASPIRATIONS, field.kind, "learning", path[1],
                        item["target_skill_ref_str"], path[-1])
            else:
                continue
        else:
            continue
        if slot in result:
            raise TemplateError("Ambiguous reusable source field.")
        result[slot] = key
    return result


def template_proposal(workspace, payload, *, max_donor=MAX_ARCHIVE):
    """Read-only comparison. Only existing review and Core seal can write a revision."""
    if not workspace.diagnostic or not workspace.diagnostic["verified"]:
        raise TemplateError("Open a Core-verified target profile before using templates.")
    if not isinstance(payload, dict) or payload.get("mode") not in ("preset", "donor"):
        raise TemplateError("Choose a supported template source.")
    mode = payload["mode"]
    if set(payload) != {"mode", "draft", "preset" if mode == "preset" else "donor"}:
        raise TemplateError("Malformed template request.")
    policy = editable_fields(workspace.files)
    draft = payload["draft"]
    if not isinstance(draft, dict) or not set(draft) <= set(policy):
        raise TemplateError("Draft includes unsupported fields.")
    values = {key: field_value(workspace.files, field) for key, field in policy.items()}
    for key, value in draft.items():
        values[key] = valid_value(policy[key], value)

    target_slots = slots(workspace.files, policy)
    suggestions, skipped, unchanged = [], [], 0
    notes = ["Identity, body, calibration, constraints and recorded progress stay with the target.",
             "These are candidate declarations, not verified abilities or runtime authorization."]
    if mode == "preset":
        preset = payload["preset"]
        if not isinstance(preset, str) or preset not in PRESETS:
            raise TemplateError("Unknown template preset.")
        label, _, settings = PRESETS[preset]
        origin = {"type": "preset", "label": label, "id": preset}
        permitted = set(target_slots.values())
        candidates = []
        for key, value in settings.items():
            if key not in permitted:
                skipped.append({"label": key, "reason": "No compatible editable field in the target."})
            else:
                candidates.append((key, value, "Illustrative preset value; review for this robot."))
        notes.append("Preset weights are example starting points, not OpenRGD normative defaults.")
    else:
        raw = donor_bytes(payload["donor"], max_donor)
        try:
            donor = Workspace(workspace.core)
            donor.open(read_archive(raw))
        except (ValueError, OSError):
            raise TemplateError("The donor RGD archive could not be inspected.") from None
        if not donor.diagnostic or not donor.diagnostic["verified"]:
            raise TemplateError("Donor source integrity is not verified.")
        version = standard_version(workspace.files)
        if not version or version != standard_version(donor.files):
            raise TemplateError("Donor and target must declare the same RGD standard version.")
        donor_policy = editable_fields(donor.files)
        donor_slots = slots(donor.files, donor_policy)
        origin = {"type": "donor", "label": "Imported verified RGD",
                  "source_root": donor.diagnostic["integrity"]["payload"]["computed"],
                  "standard_version": version}
        candidates = []
        for slot, donor_key in donor_slots.items():
            target_key = target_slots.get(slot)
            if target_key is None:
                skipped.append({"label": donor_policy[donor_key].label,
                                "reason": "No exact compatible slot in the target."})
                continue
            field = policy[target_key]
            reason = "Matching editable declaration in the verified donor."
            if field.group == "mission":
                reason = "Matching aspiration ID and metric or learning goal and skill reference; review semantic fit."
            candidates.append((target_key, field_value(donor.files, donor_policy[donor_key]), reason))
        notes.append("Matching references do not establish text semantics or installed capabilities; review these separately.")
    for key, value, reason in candidates:
        field = policy[key]
        try:
            value = valid_value(field, value)
        except (ValueError, OverflowError):
            skipped.append({"label": field.label, "reason": "Value is outside the target editor bounds."})
            continue
        if values[key] == value:
            unchanged += 1
            continue
        suggestions.append({"key": key, "label": field.label, "group": field.group,
                            "file": field.file, "path": list(field.path),
                            "before": values[key], "value": value, "reason": reason,
                            "context": field.context})
    return {"origin": origin, "suggestions": suggestions, "skipped": skipped,
            "unchanged": unchanged, "notes": notes}
