def Q(difficulty, topic, text, options, explanation):
    """Build one extra question; the first option is the correct answer."""
    return {
        "difficulty": difficulty,
        "topic": topic,
        "text": text,
        "options": list(options),
        "answer": 0,
        "explanation": explanation,
    }
