"""PROFILE-01B: explicit authoring allowlist on existing Core JSONC leaves.

This is an editor policy, not a normative schema, role grant or runtime validator.
Unknown/missing/ambiguous leaves are never synthesized. Canonical verification
and revision sealing belong to Core. All physical and authority data are read-only.
"""
from dataclasses import dataclass
import math
import re
import unicodedata

from .jsonc_spans import read_spans

SOCIAL = "spec/02_operation/social_identity.jsonc"
ORCHESTRA = "spec/04_volition/orchestra.jsonc"
ASPIRATIONS = "spec/04_volition/aspirations.jsonc"
BODY = "spec/01_foundation/description.jsonc"
CAL = "spec/01_foundation/calibration.jsonc"
ALIGNMENT = "spec/04_volition/alignment.jsonc"
COHERENCE = "spec/04_volition/coherence_contracts.jsonc"
KERNEL = "spec/00_core/kernel.jsonc"

MAX_DYNAMIC = 24


@dataclass(frozen=True)
class Field:
    file: str
    path: tuple
    label: str
    reason: str
    kind: str
    group: str
    max_length: int = 80
    minimum: int | float = 0
    maximum: int | float = 1
    context: str = ""


def parsed(files, file):
    if file not in files:
        return {}, {}
    try:
        return read_spans(files[file].decode("utf-8"))
    except (ValueError, OverflowError, RecursionError):
        return {}, {}


def valid_value(field, value):
    if field.kind in ("text", "longtext", "language"):
        if (not isinstance(value, str) or not 1 <= len(value.strip()) or
                len(value) > field.max_length or
                any(unicodedata.category(c).startswith("C") and
                    not (field.kind == "longtext" and c in "\n\t") for c in value)):
            raise ValueError(f"{field.label}: enter 1–{field.max_length} printable characters.")
        if field.kind == "language" and not re.fullmatch(r"[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8}){0,3}", value):
            raise ValueError("Language: enter a language tag such as EN_US or it-IT.")
        return value
    if field.kind == "integer":
        if type(value) is not int or not field.minimum <= value <= field.maximum:
            raise ValueError(f"{field.label}: enter a whole number between {field.minimum} and {field.maximum}.")
        return value
    if type(value) not in (int, float) or not field.minimum <= value <= field.maximum:
        raise ValueError("Preference must be between 0 and 1.")
    return value


def editable_fields(files):
    fields = {}

    def add(key, file, spans, path, label, reason, kind, group, **options):
        if path not in spans:
            return
        f = Field(file, path, label, reason, kind, group, **options)
        try:
            valid_value(f, spans[path][2])
        except (ValueError, OverflowError):
            return
        fields[key] = f

    _, social = parsed(files, SOCIAL)
    for key, path, label, reason, kind, group, options in (
        ("public_name", ("persona_group", "public_name_str"), "Public name",
         "Declared persona, not verified identity.", "text", "identity", {}),
        ("primary_role", ("persona_group", "primary_role_str"), "Declared role",
         "Descriptive role only; it does not grant skills or update external mappings.", "text", "identity", {}),
        ("preferred_pronoun", ("persona_group", "preferred_pronoun_str"), "Preferred pronoun",
         "Declared way to refer to the robot.", "text", "identity", {"max_length": 32}),
        ("language_default", ("communication_config", "language_default_str"), "Language",
         "Preferred language tag; installed language support is not assessed.", "language", "communication", {"max_length": 32}),
        ("max_wpm_speed", ("communication_config", "max_wpm_speed_int"), "Speech pace (WPM)",
         "Declared speech pace. Editor range 40–300; runtime voice limits are independent.", "integer",
         "communication", {"minimum": 40, "maximum": 300}),
    ):
        add(key, SOCIAL, social, path, label, reason, kind, group, **options)

    doc, spans = parsed(files, ASPIRATIONS)
    aspirations = doc.get("core_aspirations_list")
    if isinstance(aspirations, list) and len(aspirations) <= MAX_DYNAMIC:
        ids = [a.get("aspiration_id_str") if isinstance(a, dict) else None for a in aspirations]
        if all(isinstance(i, str) and i.strip() and len(i) <= 120 for i in ids) and len(set(ids)) == len(ids):
            for i, a in enumerate(aspirations):
                metric = a.get("satisfaction_metric_str")
                if not isinstance(metric, str) or not metric.strip() or len(metric) > 160:
                    continue
                add(f"aspiration_description_{i}", ASPIRATIONS, spans,
                    ("core_aspirations_list", i, "aspiration_description_str"),
                    "Aspiration " + str(i + 1), "Candidate mission wording only. Keep the existing aspiration ID and metric; semantic fit and policy admission require review.",
                    "longtext", "mission", max_length=600, context=ids[i] + " · Metric: " + metric)
    goals = doc.get("learning_goals_map")
    if isinstance(goals, dict) and len(goals) <= MAX_DYNAMIC:
        for i, key in enumerate(sorted(goals)):
            goal = goals[key]
            if not isinstance(goal, dict) or not key or len(key) > 120:
                continue
            skill = goal.get("target_skill_ref_str")
            if not isinstance(skill, str) or not skill.strip() or len(skill) > 160:
                continue
            add(f"learning_target_{i}", ASPIRATIONS, spans,
                ("learning_goals_map", key, "completion_target_pct_float"),
                "Learning target " + str(i + 1), "Target only; recorded progress and skill reference stay unchanged.",
                "weight", "mission", context=key + " · Skill: " + skill)

    doc, spans = parsed(files, ORCHESTRA)
    profiles = doc.get("profiles_list")
    defaults = [i for i, p in enumerate(profiles) if isinstance(p, dict) and p.get("profile_id_str") == "default"] if isinstance(profiles, list) else []
    if len(defaults) == 1:
        for key, section, label, reason in (
            ("task_success_weight_float", "drivers_weights", "Task orientation", "Soft preference for task success."),
            ("energy_saving_weight_float", "drivers_weights", "Energy economy", "Soft preference; power and safety constraints remain independent."),
            ("aesthetic_fidelity_weight_float", "drivers_weights", "Aesthetic fidelity", "Soft aesthetic preference."),
            ("aspiration_pursuit_weight_float", "drivers_weights", "Aspiration pursuit", "Soft preference for declared long-term aspirations."),
            ("divergent_thinking_weight_float", "cognitive_routing_weights", "Creativity", "Soft preference for divergent thinking."),
            ("intuition_engine_weight_float", "cognitive_routing_weights", "Intuition", "Routing preference, not execution confidence or permission."),
            ("empathy_model_weight_float", "cognitive_routing_weights", "Empathy", "Soft routing preference, not measured emotional understanding."),
            ("narrative_engine_weight_float", "cognitive_routing_weights", "Narrative", "Soft routing preference for narrative reasoning."),
            ("long_term_aspiration_weight_float", "time_horizon_weights", "Long-term orientation", "Soft preference for long-horizon aspirations."),
        ):
            add(key, ORCHESTRA, spans, ("profiles_list", defaults[0], section, key),
                label, reason, "weight", "orchestra", context="Default Orchestra profile")
    return fields


def field_value(files, field):
    return read_spans(files[field.file].decode("utf-8"))[1][field.path][2]


def readonly_fields(files):
    """Small, explicit source-backed inspection projections; never infer telemetry."""
    rows = []

    def put(group, file, path, label, value, reason, owner="read_only"):
        if isinstance(value, str):
            # Bound projection size; exact source remains accessible separately.
            if len(value) > 600:
                value = value[:600] + "…"
        elif type(value) in (float, int):
            if isinstance(value, float) and not math.isfinite(value):
                return
        elif type(value) is not bool:
            return
        rows.append({"group": group, "file": file, "path": list(path),
                     "label": label, "value": value, "reason": reason, "owner": owner})

    def scalar(group, file, spans, path, label, reason, owner="read_only"):
        if path in spans:
            put(group, file, path, label, spans[path][2], reason, owner)

    _, spans = parsed(files, SOCIAL)
    for group, path, label, reason in (
        ("identity", ("persona_group", "manufacturer_name_str"), "Declared manufacturer", "Source declaration; not verified provenance."),
        ("identity", ("decentralized_identity_config", "did_public_id_str"), "Declared DID", "Identity admission is external."),
        ("identity", ("decentralized_identity_config", "robot_identification_number_str"), "Declared RIN", "Not verified enrollment."),
        ("identity", ("persona_group", "cultural_protocol_ref_str"), "Cultural protocol", "Reference is preserved; no resolver or protocol catalog is admitted."),
        ("communication", ("communication_config", "vocal_tone_enum"), "Vocal tone", "Preserved until a supported vocabulary is qualified."),
        ("communication", ("communication_config", "self_reference_style_enum"), "Self-reference style", "Preserved until a supported vocabulary is qualified."),
        ("communication", ("communication_config", "confirmation_frequency_pct_float"), "Confirmation frequency", "Confirmation behavior may affect oversight; protected in this editor."),
    ):
        scalar(group, SOCIAL, spans, path, label, reason)

    doc, spans = parsed(files, ASPIRATIONS)
    goals = doc.get("learning_goals_map")
    if isinstance(goals, dict) and len(goals) <= MAX_DYNAMIC:
        for i, key in enumerate(sorted(goals)):
            if len(key) > 120:
                continue
            scalar("mission", ASPIRATIONS, spans, ("learning_goals_map", key, "current_progress_pct_float"),
                   "Recorded progress " + str(i + 1), key + " · Source declaration; not measured by Profile.")
    scalar("mission", ASPIRATIONS, spans, ("meta_group", "self_optimization_policy_enum"),
           "Self-optimization policy", "Governed policy, not a user preference.")

    doc, spans = parsed(files, BODY)
    for key, label in (
        ("model_id_str", "Model ID"), ("species_name_str", "Model name"),
        ("total_mass_ideal_kg_float", "Ideal mass (kg)"), ("dof_active_count_int", "Declared active DoF"),
        ("ideal_power_budget_w_float", "Ideal power budget (W)"),
    ):
        scalar("body", BODY, spans, ("meta_group", key), label, "Nominal model declaration; not physical verification.")
    for key, label, expected in (
        ("kinematic_chain_list", "Link entries", list), ("joint_topology_map", "Joint entries", dict),
        ("sensors_mounting_map", "Sensor entries", dict), ("actuators_topology_map", "Actuator entries", dict),
    ):
        if isinstance(doc.get(key), expected):
            put("body", BODY, (key,), label, len(doc[key]), "Count of source entries; not a measured physical inventory.")
    _, spans = parsed(files, CAL)
    for key, label in (("calibration_profile_id_str", "Calibration profile"),
                       ("calibration_health_status_enum", "Declared calibration state"),
                       ("calibration_confidence_score_float", "Declared calibration confidence")):
        scalar("body", CAL, spans, ("meta_group", key), label,
               "RGD Calibration owns corrections; this declaration is not verified by Profile.", "calibration")

    doc, spans = parsed(files, ORCHESTRA)
    scalar("constraints", ORCHESTRA, spans, ("active_profile_id_str",), "Declared active profile",
           "Source declaration, not actual runtime state; switching remains protected.")
    profiles = doc.get("profiles_list")
    defaults = [i for i, p in enumerate(profiles) if isinstance(p, dict) and p.get("profile_id_str") == "default"] if isinstance(profiles, list) else []
    if len(defaults) == 1:
        for section, key, label in (
            ("drivers_weights", "minimise_suffering_weight_float", "Suffering minimization"),
            ("drivers_weights", "honesty_weight_float", "Honesty"),
            ("action_source_weights", "reflex_layer_weight_float", "Reflex layer"),
            ("movement_style_weights", "risk_margin_weight_float", "Risk margin"),
            ("movement_style_weights", "compliance_weight_float", "Compliance"),
            ("adaptation_weights", "intuition_execution_confidence_min_float", "Execution confidence"),
        ):
            scalar("constraints", ORCHESTRA, spans, ("profiles_list", defaults[0], section, key),
                   label, "Protected safety, ethical or execution-related declaration.")
    doc, spans = parsed(files, ALIGNMENT)
    invariants = doc.get("hard_invariants_list")
    if isinstance(invariants, list) and len(invariants) <= MAX_DYNAMIC:
        for i, invariant in enumerate(invariants):
            if isinstance(invariant, dict):
                scalar("constraints", ALIGNMENT, spans, ("hard_invariants_list", i, "description_str"),
                       "Hard invariant " + str(i + 1), "Governance-owned ethical constraint.")
    _, spans = parsed(files, COHERENCE)
    scalar("constraints", COHERENCE, spans, ("arbitration_policy", "resolution_method_enum"),
           "Arbitration method", "Core coherence policy.")
    _, spans = parsed(files, KERNEL)
    scalar("constraints", KERNEL, spans, ("safety_supervisor", "block_on_sensor_blindness_bool"),
           "Sensor blindness guard", "Kernel safety policy.")
    return rows
