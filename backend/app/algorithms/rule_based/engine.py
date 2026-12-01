"""MunGPT Rule-Based: a documented expert system with an explicit decision tree.

No disease dataset is used. The knowledge base below contains symptom concepts,
conservative triage rules and generic self-care guidance written for this
research prototype; every fired rule is reported back to the user.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.schemas.models import (
    AlgorithmDetail,
    ChatRequest,
    ChatResponse,
    MedicalDocument,
    RankedDocument,
    RuleTrace,
    SafetyAssessment,
    Urgency,
)
from app.safety.engine import combine_urgency
from app.services.retrieval import retrieve
from app.utils.text import (
    build_search_terms,
    extract_duration,
    extract_severity,
    find_phrases,
    negated_phrases,
    normalise,
    sentence_split,
    truncate,
)

ALGORITHM_NAME = "Rule-Based Expert System"
ALGORITHM_SHORT = "rule_based"


@dataclass(frozen=True)
class Symptom:
    key: str
    label: str
    synonyms: tuple[str, ...]
    system: str


SYMPTOMS: tuple[Symptom, ...] = (
    Symptom("fever", "Fever", ("fever", "high temperature", "temperature", "chills", "shivering"), "general"),
    Symptom("cough", "Cough", ("cough", "coughing", "dry cough", "wet cough", "productive cough"), "respiratory"),
    Symptom("sore_throat", "Sore throat", ("sore throat", "throat pain", "painful swallowing", "scratchy throat"), "respiratory"),
    Symptom("runny_nose", "Runny or blocked nose", ("runny nose", "blocked nose", "stuffy nose", "nasal congestion", "congestion"), "respiratory"),
    Symptom("sneezing", "Sneezing", ("sneezing", "sneeze"), "respiratory"),
    Symptom("shortness_of_breath", "Shortness of breath", ("shortness of breath", "breathless", "breathlessness", "difficulty breathing", "hard to breathe", "wheezing"), "respiratory"),
    Symptom("chest_tightness", "Chest tightness", ("chest tightness", "tight chest", "chest pressure"), "respiratory"),
    Symptom("chest_pain", "Chest pain", ("chest pain", "chest discomfort", "pain in my chest", "pain in the chest", "chest hurts"), "cardiac"),
    Symptom("wheezing", "Wheezing", ("wheezing", "whistling breath"), "respiratory"),
    Symptom("headache", "Headache", ("headache", "head pain", "head ache", "migraine"), "neurological"),
    Symptom("light_sensitivity", "Light sensitivity", ("light sensitivity", "sensitivity to light", "light hurts my eyes"), "neurological"),
    Symptom("dizziness", "Dizziness", ("dizzy", "dizziness", "lightheaded", "light headed", "vertigo"), "neurological"),
    Symptom("nausea", "Nausea", ("nausea", "nauseous", "feel sick", "queasy"), "gastrointestinal"),
    Symptom("vomiting", "Vomiting", ("vomiting", "vomited", "throwing up", "threw up"), "gastrointestinal"),
    Symptom("diarrhea", "Diarrhoea", ("diarrhea", "diarrhoea", "loose stools", "watery stool"), "gastrointestinal"),
    Symptom("abdominal_pain", "Abdominal pain", ("abdominal pain", "stomach pain", "stomach ache", "belly pain", "tummy ache", "cramps"), "gastrointestinal"),
    Symptom("heartburn", "Heartburn", ("heartburn", "acid reflux", "reflux", "burning in my chest after eating"), "gastrointestinal"),
    Symptom("constipation", "Constipation", ("constipation", "cannot pass stool", "hard stools"), "gastrointestinal"),
    Symptom("burning_urination", "Burning when passing urine", ("burning urination", "burning when i pee", "pain when urinating", "stinging when i pee"), "urinary"),
    Symptom("frequent_urination", "Frequent urination", ("frequent urination", "urinating often", "peeing often", "urge to urinate"), "urinary"),
    Symptom("rash", "Rash", ("rash", "skin rash", "red patches", "skin redness"), "skin"),
    Symptom("itching", "Itching", ("itching", "itchy", "itch"), "skin"),
    Symptom("hives", "Hives", ("hives", "welts", "urticaria"), "skin"),
    Symptom("joint_pain", "Joint pain", ("joint pain", "painful joints", "knee pain", "ankle pain", "wrist pain"), "musculoskeletal"),
    Symptom("joint_swelling", "Joint swelling", ("joint swelling", "swollen joint", "swollen knee", "swollen ankle"), "musculoskeletal"),
    Symptom("stiffness", "Stiffness", ("stiffness", "stiff joints", "stiff back"), "musculoskeletal"),
    Symptom("back_pain", "Back pain", ("back pain", "lower back pain", "backache"), "musculoskeletal"),
    Symptom("muscle_ache", "Muscle aches", ("muscle ache", "muscle pain", "body ache", "body aches", "aching body"), "musculoskeletal"),
    Symptom("fatigue", "Fatigue", ("fatigue", "tired", "exhausted", "no energy", "weakness"), "general"),
    Symptom("insomnia", "Sleep difficulty", ("insomnia", "cannot sleep", "trouble sleeping"), "general"),
    Symptom("palpitations", "Palpitations", ("palpitations", "heart racing", "racing heart", "irregular heartbeat"), "cardiac"),
    Symptom("sweating", "Sweating", ("sweating", "cold sweat", "sweaty"), "general"),
    Symptom("trembling", "Trembling", ("trembling", "shaking", "shaky"), "neurological"),
    Symptom("anxiety", "Anxiety", ("anxiety", "anxious", "panic", "worried", "worry"), "mental_health"),
    Symptom("low_mood", "Low mood", ("depressed", "depression", "low mood", "feeling down", "hopeless"), "mental_health"),
    Symptom("itchy_eyes", "Itchy or watery eyes", ("itchy eyes", "watery eyes", "red eyes", "eye discharge"), "eyes"),
    Symptom("ear_pain", "Ear pain", ("ear pain", "earache", "ear ache"), "ent"),
    Symptom("swollen_glands", "Swollen glands", ("swollen glands", "swollen lymph nodes", "tender neck glands"), "general"),
    Symptom("loss_of_appetite", "Loss of appetite", ("loss of appetite", "not hungry", "appetite loss"), "general"),
    Symptom("thirst", "Excessive thirst", ("very thirsty", "excessive thirst", "always thirsty"), "general"),
    Symptom("numbness", "Numbness or tingling", ("numbness", "tingling", "pins and needles"), "neurological"),
    Symptom("confusion", "Confusion", ("confused", "confusion", "disoriented"), "neurological"),
)

SYMPTOM_INDEX = {symptom.key: symptom for symptom in SYMPTOMS}


@dataclass(frozen=True)
class Cluster:
    rule_id: str
    name: str
    required: tuple[str, ...]
    supporting: tuple[str, ...]
    interpretation: str
    advice: tuple[str, ...]
    urgency: Urgency
    topics: tuple[str, ...]
    minimum_matches: int = 2


CLUSTERS: tuple[Cluster, ...] = (
    Cluster(
        "RB-101", "Upper respiratory infection pattern",
        ("cough", "sore_throat", "runny_nose"), ("fever", "sneezing", "fatigue", "headache"),
        "Symptoms reported match a pattern commonly described for self-limiting upper "
        "respiratory infections such as the common cold.",
        ("Rest, keep hydrated, and monitor your temperature.",
         "Seek review if symptoms last beyond about a week, or if breathing becomes difficult."),
        Urgency.NON_EMERGENCY, ("common cold", "sore throat"), 2,
    ),
    Cluster(
        "RB-102", "Influenza-like pattern",
        ("fever", "muscle_ache", "fatigue"), ("cough", "headache", "sore_throat", "fever"),
        "The combination of fever, body aches and fatigue is commonly described in "
        "influenza-like illness.",
        ("Rest and maintain fluid intake.",
         "People at higher risk (pregnancy, chronic illness, older age) should seek early review."),
        Urgency.NON_EMERGENCY, ("influenza", "fever"), 2,
    ),
    Cluster(
        "RB-103", "Migraine-pattern headache",
        ("headache", "nausea"), ("light_sensitivity", "vomiting"),
        "Headache with nausea and light sensitivity matches a migraine-type pattern. "
        "This does not confirm a migraine diagnosis.",
        ("Rest in a quiet, dim room and stay hydrated.",
         "Seek urgent review for a sudden severe headache, weakness, or confusion."),
        Urgency.NON_EMERGENCY, ("migraine", "headache"), 2,
    ),
    Cluster(
        "RB-104", "Gastroenteritis pattern",
        ("diarrhea", "vomiting"), ("abdominal_pain", "nausea", "fever"),
        "Diarrhoea with vomiting matches a gastrointestinal infection pattern.",
        ("Take small, frequent sips of fluid to avoid dehydration.",
         "Seek review if you cannot keep fluids down, or if there is blood in the stool."),
        Urgency.NON_EMERGENCY, ("diarrhea", "gastroenteritis"), 2,
    ),
    Cluster(
        "RB-105", "Acid reflux pattern",
        ("heartburn",), ("cough", "sore_throat", "abdominal_pain"),
        "Heartburn and reflux-type discomfort is commonly described after meals or on lying down.",
        ("Avoid large meals close to bedtime and note trigger foods.",
         "Seek review if swallowing becomes difficult or symptoms persist."),
        Urgency.NON_EMERGENCY, ("acid reflux", "heartburn"), 1,
    ),
    Cluster(
        "RB-106", "Urinary tract pattern",
        ("burning_urination", "frequent_urination"), ("abdominal_pain", "fever", "back_pain"),
        "Burning on urination with frequency matches a urinary tract pattern. "
        "Only a clinician can confirm a urinary infection.",
        ("Increase fluid intake and seek clinical review, especially with fever or back pain.",
         "Urinary symptoms in pregnancy or in men should be reviewed promptly."),
        Urgency.NON_EMERGENCY, ("urinary tract infection", "dysuria"), 2,
    ),
    Cluster(
        "RB-107", "Allergic rhinitis pattern",
        ("sneezing", "runny_nose"), ("itchy_eyes", "itching", "runny_nose"),
        "Sneezing with a runny nose and itchy eyes matches an allergic rhinitis pattern.",
        ("Reduce exposure to likely triggers and discuss antihistamines with a pharmacist or clinician.",
         "Seek emergency care if breathing difficulty or facial swelling develops."),
        Urgency.NON_EMERGENCY, ("allergic rhinitis", "hay fever"), 2,
    ),
    Cluster(
        "RB-108", "Asthma-type airway pattern",
        ("wheezing", "shortness_of_breath"), ("cough", "chest_tightness"),
        "Wheezing with breathlessness matches an airway-narrowing pattern. "
        "This is not a diagnosis of asthma.",
        ("Use your prescribed reliever inhaler as directed by your clinician.",
         "Seek emergency care if speaking in sentences is difficult or lips look blue."),
        Urgency.URGENT, ("asthma", "wheezing"), 2,
    ),
    Cluster(
        "RB-109", "Skin allergy or contact reaction pattern",
        ("rash", "itching"), ("hives",),
        "An itchy rash matches a contact or allergic skin reaction pattern.",
        ("Avoid new soaps, creams or fabrics and keep the area cool.",
         "Seek urgent care if the rash spreads rapidly with fever or breathing difficulty."),
        Urgency.NON_EMERGENCY, ("rash", "contact dermatitis"), 2,
    ),
    Cluster(
        "RB-110", "Musculoskeletal strain pattern",
        ("joint_pain", "back_pain"), ("joint_swelling", "muscle_ache", "stiffness"),
        "Localised joint or back pain without red flags is commonly described as a "
        "musculoskeletal strain pattern.",
        ("Relative rest, gentle movement and simple analgesia discussed with a pharmacist may help.",
         "Seek review for inability to bear weight, deformity, or numbness."),
        Urgency.NON_EMERGENCY, ("back pain", "sprain"), 2,
    ),
    Cluster(
        "RB-111", "Anxiety or panic pattern",
        ("anxiety",), ("palpitations", "sweating", "trembling", "shortness_of_breath"),
        "Palpitations with sweating, trembling or anxious thoughts matches a "
        "panic-type pattern. Cardiac causes still need clinical exclusion.",
        ("Slow breathing and grounding techniques can help during a panic episode.",
         "Seek urgent review for chest pain, fainting, or palpitations with dizziness."),
        Urgency.NON_EMERGENCY, ("anxiety", "panic attack"), 2,
    ),
    Cluster(
        "RB-112", "Dehydration risk pattern",
        ("diarrhea", "vomiting"), ("dizziness", "thirst", "fatigue"),
        "Fluid loss with dizziness or marked thirst suggests dehydration risk.",
        ("Take oral rehydration solution in small frequent sips.",
         "Seek same-day review if you cannot keep fluids down or feel increasingly drowsy."),
        Urgency.URGENT, ("dehydration", "oral rehydration"), 3,
    ),
    Cluster(
        "RB-113", "Eye or ear infection pattern",
        ("itchy_eyes", "ear_pain"), ("fever", "headache", "swollen_glands"),
        "Eye or ear symptoms with pressure or discharge match a localised "
        "infection pattern that needs clinical review.",
        ("Avoid rubbing the area and do not use leftover antibiotic drops.",
         "Seek review if vision changes or pain becomes severe."),
        Urgency.NON_EMERGENCY, ("conjunctivitis", "ear infection"), 1,
    ),
)

FALLBACK_CLUSTERS: tuple[Cluster, ...] = (
    Cluster(
        "RB-201", "Isolated cough pattern",
        ("cough",), ("fever", "sore_throat", "runny_nose"),
        "A cough without emergency features is commonly described as part of a "
        "self-limiting respiratory infection or irritation.",
        ("Keep hydrated and avoid smoke or other irritants.",
         "Seek review if the cough lasts more than three weeks, brings up blood, or comes with breathlessness."),
        Urgency.NON_EMERGENCY, ("cough", "common cold"), 1,
    ),
    Cluster(
        "RB-202", "Fever without warning features",
        ("fever",), ("cough", "headache", "fatigue", "sore_throat"),
        "A fever without emergency warning signs is commonly described in self-limiting "
        "infections. The cause cannot be determined from text alone.",
        ("Monitor your temperature, rest and keep your fluid intake up.",
         "Seek same-day review if the fever is high, lasts several days, or you feel increasingly unwell."),
        Urgency.NON_EMERGENCY, ("fever",), 1,
    ),
    Cluster(
        "RB-203", "Headache without warning features",
        ("headache",), ("nausea", "fatigue", "light_sensitivity"),
        "A headache without red flags is commonly described as tension-type or migraine-type. "
        "This rule does not distinguish between them.",
        ("Rest, hydrate and reduce screen exposure.",
         "Seek urgent review for sudden severe headache, fever with neck stiffness, weakness or confusion."),
        Urgency.NON_EMERGENCY, ("headache", "migraine"), 1,
    ),
    Cluster(
        "RB-204", "Abdominal discomfort without warning features",
        ("abdominal_pain",), ("nausea", "diarrhea", "constipation"),
        "Mild abdominal discomfort without red flags is commonly described as indigestion or "
        "a mild gastrointestinal upset.",
        ("Eat lightly and avoid alcohol or very fatty meals until it settles.",
         "Seek review if the pain localises to the lower right abdomen, or comes with fever or vomiting."),
        Urgency.NON_EMERGENCY, ("abdominal pain", "indigestion"), 1,
    ),
)


MODIFIERS: tuple[tuple[str, str, str], ...] = (
    ("pregnant", "pregnancy", "Pregnancy changes what is safe to take; discuss any medicine with a clinician."),
    ("asthma", "asthma", "Existing asthma increases the significance of new breathlessness."),
    ("diabetes", "diabetes", "Diabetes can change how infections and dehydration affect you."),
    ("immunosuppressed", "immunosuppression", "A weakened immune system lowers the threshold for clinical review."),
    ("child", "paediatric", "Symptoms in young children should be reviewed earlier."),
    ("baby", "paediatric", "Symptoms in infants should be reviewed earlier."),
    ("elderly", "older_adult", "Older adults may need earlier review for the same symptoms."),
)


def extract_symptoms(query: str) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    present: dict[str, list[str]] = {}
    denied: dict[str, list[str]] = {}
    for symptom in SYMPTOMS:
        hits = find_phrases(query, list(symptom.synonyms))
        if hits:
            present[symptom.key] = hits
        misses = negated_phrases(query, list(symptom.synonyms))
        if misses:
            denied[symptom.key] = misses
    # A negated mention must never count as present.
    for key in list(present.keys()):
        if key in denied and not [h for h in present[key] if h not in denied[key]]:
            present.pop(key, None)
    return present, denied


def _rank_documents(
    documents: list[MedicalDocument], terms: list[str], limit: int = 4,
    topics: tuple[str, ...] = (),
) -> list[RankedDocument]:
    if not documents:
        return []
    scored: list[tuple[float, MedicalDocument]] = []
    for document in documents:
        title = normalise(document.title)
        summary = normalise(document.summary)
        score = 0.0
        title_hits = 0
        for term in terms:
            if term in title and title_hits < 3:
                score += 4.0
                title_hits += 1
            elif term in summary:
                score += 1.0
        # A document whose title *is* the matched concept is the most useful reference.
        for topic in topics:
            topic_norm = normalise(topic)
            if topic_norm and topic_norm in title:
                score += 6.0
        # Medicine/diagnostic-reference titles are less useful for triage than condition topics.
        if any(word in title for word in ("medicine", "medicines", "drug", "drugs", "test", "tests")):
            score -= 5.0
        # Shorter, focused topics beat long literature records for a triage answer.
        if document.kind == "health_topic":
            score += 1.2
        if document.kind == "patient_education":
            score += 1.0
        if document.kind == "condition":
            score += 0.6
        if document.kind == "literature":
            score -= 4.0
        if document.kind == "drug_label":
            score -= 4.0
        scored.append((score, document))
    scored.sort(key=lambda item: item[0], reverse=True)
    ranked: list[RankedDocument] = []
    ceiling = max(1.0, len(terms) * 4.0)
    for index, (score, document) in enumerate(scored[:limit], start=1):
        normalised = min(0.99, score / ceiling)
        ranked.append(RankedDocument(document=document, score=round(normalised, 3), rank=index))
    return ranked


def _build_response(
    matched: dict[str, list[str]],
    clusters: list[tuple[Cluster, int]],
    safety: SafetyAssessment,
    ranked: list[RankedDocument],
    query: str,
) -> str:
    lines: list[str] = []
    if safety.escalated:
        lines.append("**Emergency warning pattern detected.** " + safety.message)
        lines.append("")

    if matched:
        labels = ", ".join(SYMPTOM_INDEX[key].label.lower() for key in matched)
        lines.append(f"I identified these symptom concepts in your message: **{labels}**.")
    else:
        lines.append(
            "I could not map your message to a symptom in the rule base, so the "
            "assessment is limited."
        )

    duration = extract_duration(query)
    severity = extract_severity(query)
    if duration or severity:
        context = []
        if duration:
            context.append(f"duration: {duration}")
        if severity:
            context.append(f"severity: {severity}")
        lines.append("Reported context — " + ", ".join(context) + ".")

    if clusters:
        lines.append("")
        lines.append("**Patterns matched by the rule base** (not diagnoses):")
        for cluster, matches in clusters:
            lines.append(f"- *{cluster.name}* — {cluster.interpretation}")
            for advice in cluster.advice:
                lines.append(f"  - {advice}")
            lines.append(f"  - Rules fired: `{cluster.rule_id}` with {matches} matching concept(s).")
    elif not safety.escalated:
        lines.append("")
        lines.append(
            "No documented symptom cluster matched with enough confidence. To give a more "
            "useful triage, tell me the main symptom, how long it has lasted, and whether it "
            "is getting worse."
        )

    if ranked:
        lines.append("")
        lines.append("**What the retrieved references say**")
        for item in ranked[:3]:
            if item.document.kind == "literature":
                journal = item.document.metadata.get("journal") or "PubMed"
                lines.append(f"- {item.document.title} — *{journal}* [{item.rank}]")
                continue
            first = sentence_split(item.document.summary)
            excerpt = first[0] if first else item.document.summary
            lines.append(f"- {truncate(excerpt, 260)} [{item.rank}]")

    lines.append("")
    lines.append(
        "This is rule-based triage guidance for an academic prototype. It cannot confirm or "
        "exclude a diagnosis, and it does not replace assessment by a clinician."
    )
    return "\n".join(lines)


def _confidence(matched: dict[str, list[str]], clusters: int) -> str:
    if not matched:
        return (
            "Low coverage: no rule-base symptom concept matched. The triage reflects the safety "
            "engine only, not a clinical assessment."
        )
    coverage = len(matched) / 8
    level = "moderate" if coverage >= 0.25 else "limited"
    return (
        f"{level.capitalize()} rule coverage: {len(matched)} symptom concept(s) matched and "
        f"{clusters} cluster rule(s) fired. Coverage measures how much of the rule base was "
        "triggered, not the probability of any disease."
    )


async def respond(request: ChatRequest, safety: SafetyAssessment) -> ChatResponse:
    started = time.perf_counter()
    retrieval = await retrieve(request.query, request.limit)
    present, denied = extract_symptoms(request.query)
    normalised = normalise(request.query)

    traces: list[RuleTrace] = []
    fired_clusters: list[tuple[Cluster, int]] = []

    def evaluate(cluster: Cluster) -> tuple[bool, list[str], int]:
        hits = [key for key in cluster.required if key in present]
        support = [key for key in cluster.supporting if key in present and key not in hits]
        matched_count = len(hits) + len(support)
        fired = (
            len(hits) >= min(cluster.minimum_matches, len(cluster.required))
            and matched_count >= cluster.minimum_matches
        )
        return fired, hits + support, matched_count

    for cluster in CLUSTERS:
        fired, evidence, matched_count = evaluate(cluster)
        if fired:
            fired_clusters.append((cluster, matched_count))
        traces.append(
            RuleTrace(
                rule_id=cluster.rule_id,
                label=cluster.name,
                fired=fired,
                effect=f"triage → {cluster.urgency.value}" if fired else "no effect",
                evidence=evidence,
            )
        )

    # Broader, lower-specificity rules only apply when nothing more specific fired.
    if not fired_clusters:
        for cluster in FALLBACK_CLUSTERS:
            fired, evidence, matched_count = evaluate(cluster)
            traces.append(
                RuleTrace(
                    rule_id=cluster.rule_id,
                    label=cluster.name,
                    fired=fired,
                    effect=f"triage → {cluster.urgency.value}" if fired else "no effect (specific rule already matched)",
                    evidence=evidence,
                )
            )
            if fired:
                fired_clusters.append((cluster, matched_count))
                break

    modifier_hits: list[str] = []
    for token, label, note in MODIFIERS:
        if token in normalised:
            modifier_hits.append(label)
            traces.append(
                RuleTrace(
                    rule_id=f"RB-M-{label}",
                    label=f"Context modifier: {label}",
                    fired=True,
                    effect=note,
                    evidence=[token],
                )
            )

    urgency = safety.urgency
    for cluster, _ in fired_clusters:
        urgency = combine_urgency(urgency, cluster.urgency)
    if not present:
        urgency = combine_urgency(urgency, Urgency.INSUFFICIENT_INFORMATION)

    for flag in safety.flags:
        traces.append(
            RuleTrace(
                rule_id=flag.rule_id,
                label=flag.label,
                fired=True,
                effect=f"safety → {flag.severity}",
                evidence=[flag.evidence],
            )
        )

    ranking_terms = build_search_terms(request.query)
    for key in present:
        ranking_terms.extend(SYMPTOM_INDEX[key].label.lower().split())
    topics: list[str] = []
    for cluster, _ in fired_clusters:
        for topic in cluster.topics:
            topics.append(topic)
            ranking_terms.extend(topic.split())
    ranked = _rank_documents(
        retrieval.documents, [t for t in set(ranking_terms) if t], limit=4, topics=tuple(topics)
    )

    response_text = _build_response(present, fired_clusters, safety, ranked, request.query)

    documents = [item.document for item in ranked] if ranked else retrieval.documents[:3]
    return ChatResponse(
        chatbot_id="rule_based",
        algorithm_name=ALGORITHM_NAME,
        algorithm_short=ALGORITHM_SHORT,
        user_query=request.query,
        response_text=response_text,
        urgency_level=urgency,
        safety_flags=safety.flags,
        retrieved_sources=documents,
        relevance_scores=[item.score for item in ranked],
        processing_time_ms=int((time.perf_counter() - started) * 1000),
        api_latency_ms=retrieval.api_latency_ms,
        confidence_explanation=_confidence(present, len(fired_clusters)),
        safety_message=safety.message,
        safety_reasoning=safety.reasoning,
        source_statuses=retrieval.sources,
        detail=AlgorithmDetail(
            preprocessing={
                "normalised_query": normalised,
                "symptoms_present": sorted(present.keys()),
                "symptoms_denied": sorted(denied.keys()),
                "duration": extract_duration(request.query),
                "severity": extract_severity(request.query),
                "context_modifiers": modifier_hits,
                "decision_tree": {
                    "step_1_safety": safety.urgency.value,
                    "step_2_symptom_extraction": len(present),
                    "step_3_cluster_rules": [cluster.rule_id for cluster, _ in fired_clusters],
                    "step_4_triage": urgency.value,
                },
            },
            ranking=ranked,
            rules=traces,
            retrieval_terms=retrieval.terms,
            notes=[
                "Deterministic: identical input and retrieved documents produce identical output.",
                "A symptom concept match is not a disease diagnosis.",
                "Negation handling: denied symptoms are excluded before rules run.",
            ],
        ),
    )
