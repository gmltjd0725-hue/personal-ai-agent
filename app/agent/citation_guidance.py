
def add_citation_guidance(question, evidence):
    if not isinstance(question, str):
        raise TypeError("Question must be text")
    if not isinstance(evidence, list):
        raise TypeError("Evidence must be a list")

    valid_ids = sorted({
        item["id"]
        for item in evidence
        if isinstance(item, dict)
        and type(item.get("id")) is int
        and item["id"] > 0
    })

    if valid_ids:
        ids = ", ".join(f"[{number}]" for number in valid_ids)
        instruction = (
            "CITATION REQUIREMENTS:\n"
            f"Available evidence citations: {ids}\n"
            "For each factual code claim, cite the matching "
            "evidence using only these IDs.\n"
            "Use an ID only when its supplied excerpt supports "
            "the specific claim.\n"
            "Never invent evidence IDs, file paths, line numbers, "
            "or source content.\n"
            "If the evidence does not support a claim, say that "
            "it cannot be verified.\n"
            "Do not treat static code as proof of runtime behavior."
        )
    else:
        instruction = (
            "CITATION REQUIREMENTS:\n"
            "No numbered evidence citations are available.\n"
            "Do not invent citation numbers.\n"
            "State clearly when code claims cannot be verified."
        )

    return question + "\n\n" + instruction
