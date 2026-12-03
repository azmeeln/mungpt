"""Shared healthcare safety engine.

Runs before any algorithm and cannot be overridden by an algorithm or an LLM.
Rules are restricted to widely published emergency warning signs; no numeric
clinical thresholds are invented here.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.schemas.models import SafetyAssessment, SafetyFlag, Urgency
from app.utils.text import find_phrases, negated_phrases

EMERGENCY_MESSAGE = (
    "Your symptoms may require immediate medical attention. Contact emergency "
    "services now."
)


@dataclass(frozen=True)
class RedFlag:
    rule_id: str
    category: str
    label: str
    phrases: tuple[str, ...]
    severity: str  # "emergency" | "urgent"
    guidance: str


RED_FLAGS: tuple[RedFlag, ...] = (
    RedFlag(
        "SF-001", "cardiac", "Chest pain with cardiac warning features",
        ("chest pain", "chest pressure", "chest tightness", "crushing chest pain",
         "pain in my chest", "chest discomfort", "pressure in my chest"),
        "emergency",
        "Chest pain with breathlessness, sweating or pain spreading to the arm, "
        "jaw or back needs emergency assessment.",
    ),
    RedFlag(
        "SF-002", "stroke", "Stroke warning signs",
        ("face drooping", "face is drooping", "slurred speech", "cannot speak",
         "can't speak", "sudden weakness on one side", "numbness on one side",
         "sudden vision loss", "loss of vision in one eye", "worst headache of my life"),
        "emergency",
        "Sudden facial drooping, arm weakness or speech difficulty are stroke "
        "warning signs and need emergency care.",
    ),
    RedFlag(
        "SF-003", "respiratory", "Severe breathing difficulty",
        ("cannot breathe", "can't breathe", "cant breathe", "cannot catch my breath",
         "can't catch my breath", "gasping for air", "severe shortness of breath",
         "struggling to breathe", "hard to breathe", "not breathing", "stopped breathing",
         "difficulty breathing", "difficulty in breathing", "trouble breathing",
         "blue lips", "lips are blue", "lips are turning blue", "lips turning blue",
         "bluish lips", "turning blue", "grey lips", "cyanosis", "choking",
         "cannot get enough air"),
        "emergency",
        "Severe difficulty breathing requires emergency assessment.",
    ),
    RedFlag(
        "SF-004", "allergic", "Severe allergic reaction",
        ("throat closing", "throat is closing", "throat swelling", "swollen tongue",
         "tongue swelling", "swollen face", "lips swelling", "anaphylaxis"),
        "emergency",
        "Swelling of the tongue, throat or face can be a severe allergic reaction.",
    ),
    RedFlag(
        "SF-005", "bleeding", "Severe or uncontrolled bleeding",
        ("severe bleeding", "bleeding won't stop", "bleeding will not stop",
         "vomiting blood", "coughing up blood", "blood in vomit", "black tarry stool",
         "heavy bleeding"),
        "emergency",
        "Uncontrolled bleeding or blood in vomit requires emergency care.",
    ),
    RedFlag(
        "SF-006", "neurological", "Loss of consciousness or seizure",
        ("unconscious", "passed out", "fainted", "unresponsive", "seizure",
         "convulsion", "not waking up"),
        "emergency",
        "Loss of consciousness, unresponsiveness or a seizure requires emergency care.",
    ),
    RedFlag(
        "SF-007", "mental_health", "Self-harm or suicide risk",
        ("suicide", "suicidal", "kill myself", "end my life", "self harm",
         "hurt myself", "want to die"),
        "emergency",
        "Thoughts of suicide or self-harm need immediate support from emergency "
        "services or a crisis line.",
    ),
    RedFlag(
        "SF-008", "obstetric", "Bleeding or severe pain in pregnancy",
        ("pregnant and bleeding", "bleeding during pregnancy", "pregnancy bleeding",
         "severe abdominal pain in pregnancy"),
        "emergency",
        "Bleeding or severe abdominal pain during pregnancy needs urgent obstetric assessment.",
    ),
    RedFlag(
        "SF-009", "infection", "Possible meningitis warning pattern",
        ("stiff neck", "neck stiffness", "sensitivity to light", "light hurts my eyes"),
        "urgent",
        "Fever with neck stiffness or light sensitivity needs urgent assessment.",
    ),
    RedFlag(
        "SF-010", "abdominal", "Severe abdominal pain",
        ("severe abdominal pain", "severe stomach pain", "unbearable stomach pain",
         "abdomen is rigid", "rigid abdomen"),
        "urgent",
        "Severe or rigid abdominal pain needs same-day medical assessment.",
    ),
    RedFlag(
        "SF-011", "dehydration", "Unable to keep fluids down",
        ("cannot keep fluids down", "can't keep fluids down", "cannot keep water down",
         "vomiting everything", "signs of dehydration"),
        "urgent",
        "Being unable to keep fluids down can lead to dehydration and needs medical review.",
    ),
    RedFlag(
        "SF-012", "urinary", "Blood in urine",
        ("blood in urine", "blood in my urine", "bloody urine", "peeing blood"),
        "urgent",
        "Blood in urine should be assessed by a clinician.",
    ),
    RedFlag(
        "SF-013", "vital_signs", "Fainting or near-fainting with palpitations",
        ("heart racing and dizzy", "palpitations and fainting", "irregular heartbeat and chest pain"),
        "urgent",
        "Palpitations with dizziness or chest pain need prompt assessment.",
    ),
    RedFlag(
        "SF-014", "hepatic", "Jaundice (yellow skin or eyes)",
        ("yellow skin", "yellowing of the skin", "skin has turned yellow", "yellow eyes",
         "yellowing of the eyes", "jaundice", "dark urine"),
        "urgent",
        "Yellowing of the skin or eyes needs same-day medical assessment.",
    ),
)

# Urgent-level context rules (do not by themselves imply emergency).
URGENT_CONTEXT: tuple[RedFlag, ...] = (
    RedFlag(
        "SF-020", "fever", "High or persistent fever",
        ("high fever", "fever for days", "fever that won't go away", "persistent fever"),
        "urgent",
        "A high or persistent fever should be reviewed by a clinician.",
    ),
    RedFlag(
        "SF-021", "injury", "Significant injury or burn",
        ("deep cut", "deep wound", "serious burn", "large burn", "head injury",
         "hit my head", "possible fracture", "bone sticking out"),
        "urgent",
        "Significant injuries, burns or head trauma need same-day assessment.",
    ),
    RedFlag(
        "SF-022", "thrombosis", "One-sided leg swelling",
        ("swollen leg", "swelling in one leg", "calf swelling", "one leg is swollen"),
        "urgent",
        "New one-sided leg swelling should be assessed promptly.",
    ),
    RedFlag(
        "SF-023", "vision", "Sudden change in vision",
        ("sudden blurry vision", "sudden vision changes", "double vision",
         "cannot see out of one eye"),
        "urgent",
        "Sudden vision changes need prompt medical review.",
    ),
)

# Combination rules: require two independently-present findings.
COMBINATIONS: tuple[tuple[str, str, str, str, str], ...] = (
    ("SF-101", "cardiac", "Chest pain together with breathlessness or sweating",
     "chest pain", "shortness of breath"),
    ("SF-102", "cardiac", "Chest pain radiating to the arm or jaw",
     "chest pain", "radiating to"),
    ("SF-103", "infection", "Fever with neck stiffness",
     "fever", "stiff neck"),
    ("SF-104", "allergic", "Hives with breathing difficulty",
     "hives", "difficulty breathing"),
    ("SF-105", "respiratory", "Cough with blood",
     "cough", "coughing up blood"),
)


def assess(query: str) -> SafetyAssessment:
    flags: list[SafetyFlag] = []
    reasoning: list[str] = []
    negated: list[str] = []

    for rule in RED_FLAGS + URGENT_CONTEXT:
        matches = find_phrases(query, list(rule.phrases))
        if matches:
            flags.append(
                SafetyFlag(
                    rule_id=rule.rule_id,
                    category=rule.category,
                    label=rule.label,
                    evidence=", ".join(matches[:3]),
                    severity=rule.severity,  # type: ignore[arg-type]
                )
            )
            reasoning.append(f"{rule.rule_id}: matched {matches[0]!r} → {rule.severity} ({rule.guidance})")
        denied = negated_phrases(query, list(rule.phrases))
        if denied:
            negated.extend(denied)

    # Combination rules escalate only when both findings are present and un-negated.
    for rule_id, category, label, first, second in COMBINATIONS:
        if find_phrases(query, [first]) and find_phrases(query, [second]):
            flags.append(
                SafetyFlag(
                    rule_id=rule_id,
                    category=category,
                    label=label,
                    evidence=f"{first} + {second}",
                    severity="emergency",
                )
            )
            reasoning.append(f"{rule_id}: {first!r} combined with {second!r} → emergency")

    # Severe chest pain alone (without the qualifiers above) is still urgent.
    if not any(flag.category == "cardiac" for flag in flags):
        if find_phrases(query, ["severe chest pain", "chest pain"]):
            flags.append(
                SafetyFlag(
                    rule_id="SF-030",
                    category="cardiac",
                    label="Chest pain requiring same-day assessment",
                    evidence="chest pain",
                    severity="urgent",
                )
            )
            reasoning.append("SF-030: chest pain reported without emergency features → urgent")

    has_emergency = any(flag.severity == "emergency" for flag in flags)
    has_urgent = any(flag.severity == "urgent" for flag in flags)

    if has_emergency:
        urgency = Urgency.EMERGENCY
        message = (
            f"{EMERGENCY_MESSAGE} In {settings.emergency_region}, call {settings.emergency_number} "
            "or go to the nearest emergency department."
        )
    elif has_urgent:
        urgency = Urgency.URGENT
        message = (
            "Your symptoms include findings that should be assessed by a clinician today. "
            "If they worsen, seek emergency care."
        )
    else:
        urgency = Urgency.NON_EMERGENCY
        message = (
            "No emergency warning pattern was detected in this text. This is not a medical "
            "clearance — seek care if symptoms are severe, worsening or persistent."
        )

    if negated:
        reasoning.append(f"Negated findings ignored: {', '.join(sorted(set(negated))[:5])}")

    return SafetyAssessment(
        urgency=urgency,
        escalated=has_emergency,
        flags=flags,
        reasoning=reasoning,
        message=message,
        negated_terms=sorted(set(negated)),
    )


def combine_urgency(safety: Urgency, algorithm: Urgency) -> Urgency:
    """The safety engine can only raise urgency, never lower it."""
    order = {
        Urgency.INSUFFICIENT_INFORMATION: 0,
        Urgency.NON_EMERGENCY: 1,
        Urgency.URGENT: 2,
        Urgency.EMERGENCY: 3,
    }
    return safety if order[safety] >= order[algorithm] else algorithm
