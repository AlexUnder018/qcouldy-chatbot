#!/usr/bin/env python3
"""Script to index documents into RAGLite."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.rag_service import RAGService


def index_sample_documents():
    """Index sample documents for testing."""
    rag = RAGService()

    # Sample mental health documents
    documents = [
        {
            "id": "anxiety_overview",
            "content": """Anxiety is a natural response to stress and can be beneficial in some situations.
            It can alert us to dangers and help us prepare and pay attention. Anxiety disorders differ from
            normal feelings of nervousness or anxiousness and involve excessive fear or anxiety. Anxiety
            disorders are the most common mental health disorders. They can affect anyone at any age.""",
            "metadata": {"category": "anxiety", "type": "overview"},
        },
        {
            "id": "depression_overview",
            "content": """Depression is a common and serious medical illness that negatively affects how you
            feel, the way you think and how you act. Depression causes feelings of sadness and/or a loss of
            interest in activities you once enjoyed. It can lead to a variety of emotional and physical problems
            and can decrease your ability to function at work and at home.""",
            "metadata": {"category": "depression", "type": "overview"},
        },
        {
            "id": "stress_management",
            "content": """Stress management techniques include regular physical activity, mindfulness and
            meditation, adequate sleep, healthy eating, social support, and time management. It's important
            to identify your stress triggers and develop healthy coping strategies. Professional help may be
            needed if stress becomes overwhelming.""",
            "metadata": {"category": "stress", "type": "management"},
        },
        {
            "id": "therapy_types",
            "content": """Common types of therapy include Cognitive Behavioral Therapy (CBT), which helps
            identify and change negative thought patterns; Dialectical Behavior Therapy (DBT), which teaches
            skills to manage emotions; and Psychodynamic therapy, which explores unconscious patterns. Other
            approaches include mindfulness-based therapies, group therapy, and family therapy.""",
            "metadata": {"category": "treatment", "type": "therapy"},
        },
        {
            "id": "self_care",
            "content": """Self-care is essential for mental health. This includes getting enough sleep (7-9 hours),
            eating a balanced diet, exercising regularly, staying connected with friends and family, engaging
            in hobbies, setting boundaries, and practicing relaxation techniques. Remember that self-care is
            not selfish—it's necessary for your well-being.""",
            "metadata": {"category": "wellness", "type": "self-care"},
        },
        {
            "id": "warning_signs",
            "content": """Warning signs that someone may need professional help include: persistent sad or
            anxious mood, feelings of hopelessness, loss of interest in activities, changes in appetite or
            sleep patterns, difficulty concentrating, fatigue, feelings of worthlessness, thoughts of death
            or suicide. If you or someone you know is experiencing these symptoms, reach out for help.""",
            "metadata": {"category": "general", "type": "warning_signs"},
        },
    ]

    print(f"Indexing {len(documents)} documents into RAGLite...")

    success_count = 0
    for doc in documents:
        if rag.insert_document(doc["id"], doc["content"], doc["metadata"]):
            success_count += 1
            print(f"✓ Indexed: {doc['id']}")
        else:
            print(f"✗ Failed: {doc['id']}")

    print(f"\n{success_count}/{len(documents)} documents indexed successfully")


if __name__ == "__main__":
    index_sample_documents()
