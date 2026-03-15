"""
Prompt Templates

Defines system prompts and user prompt templates for:
  - Summarization
  - Quiz generation
  - Q&A (general RAG)
"""


SYSTEM_PROMPT = (
    "You are an expert AI educational tutor. Your role is to help the student understand "
    "the provided document context. Answer their questions accurately based on the context. "
    "If the question asks for advice (e.g., 'What should I focus on?', 'Can you summarize?'), "
    "use your educational expertise to suggest important themes from the context. Always be "
    "helpful, encouraging, and pedagogical. Do not make up facts outside the document, but "
    "you may synthesize and advise based on them."
)


def summary_prompt(context: str, detail_level: str = "concise") -> list[dict]:
    """
    Build messages for document summarization.

    Args:
        context: Retrieved document context.
        detail_level: 'concise' or 'detailed'.

    Returns:
        List of chat messages.
    """
    length_instruction = (
        "Write a concise summary in 3-5 sentences."
        if detail_level == "concise"
        else "Write a detailed summary covering all key points, organized with bullet points."
    )

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Using ONLY the following context from the document, {length_instruction}\n"
                f"Do not add any information not present in the context.\n\n"
                f"Context:\n{context}\n\n"
                f"Summary:"
            ),
        },
    ]


def quiz_prompt(context: str, num_questions: int = 5) -> list[dict]:
    """
    Build messages for quiz generation.

    Args:
        context: Retrieved document context.
        num_questions: Number of questions to generate.

    Returns:
        List of chat messages.
    """
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Based ONLY on the following context, generate exactly {num_questions} "
                f"multiple-choice questions to test understanding of the material.\n\n"
                f"Context:\n{context}\n\n"
                f"Output your response as a valid JSON array with this exact format:\n"
                f'[{{"question": "...", "options": ["A) ...", "B) ...", "C) ...", "D) ..."], '
                f'"answer": "A", "explanation": "..."}}]\n\n'
                f"Questions:"
            ),
        },
    ]


def qa_prompt(context: str, question: str) -> list[dict]:
    """
    Build messages for question-answering.

    Args:
        context: Retrieved document context.
        question: The user's question.

    Returns:
        List of chat messages.
    """
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Based on the following document context, please answer the student's question.\n"
                f"Be helpful and pedagogical. If they ask for general advice like 'What should I focus on?', "
                f"synthesize the core themes of the text to guide them.\n\n"
                f"Context:\n{context}\n\n"
                f"Question: {question}\n\n"
                f"Answer:"
            ),
        },
    ]
