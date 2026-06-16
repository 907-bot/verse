from unittest.mock import patch, MagicMock
from src.narrative.emotion_tracker import EmotionTracker, EMOTION_KEYS, _NEUTRAL


def test_emotion_defaults():
    """Fresh agent should have all emotions at neutral (0.5)."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_001"
    emotions = tracker.get_emotions(agent_id)
    assert set(emotions.keys()) == set(EMOTION_KEYS)
    for val in emotions.values():
        assert val == _NEUTRAL


def test_emotion_update_event():
    """A threat event should raise fear and anger."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_002"
    updated  = tracker.update_emotions(agent_id, event_type="threat_detected")
    # After decay, fear should still be above neutral
    assert updated["fear"] > _NEUTRAL
    assert updated["anger"] > _NEUTRAL


def test_emotion_update_action():
    """Gathering a resource should raise joy slightly."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_003"
    updated  = tracker.update_emotions(agent_id, action_type="gather_resource")
    assert updated["joy"] > _NEUTRAL


def test_emotion_clamped():
    """Emotions must stay within [0.0, 1.0] even after many large deltas."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_004"
    for _ in range(20):
        tracker.update_emotions(agent_id, event_type="threat_detected")
    emotions = tracker.get_emotions(agent_id)
    for val in emotions.values():
        assert 0.0 <= val <= 1.0


def test_emotion_decay():
    """Emotions should decay toward neutral over repeated neutral ticks."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_005"
    # Spike fear
    tracker.update_emotions(agent_id, event_type="threat_detected")
    fear_after_spike = tracker.get_emotions(agent_id)["fear"]
    # Decay with many idle ticks
    for _ in range(30):
        tracker.update_emotions(agent_id, action_type="idle")
    fear_after_decay = tracker.get_emotions(agent_id)["fear"]
    assert fear_after_decay < fear_after_spike


def test_emotion_summary_string():
    """get_emotion_summary should return a non-empty string."""
    tracker  = EmotionTracker()
    agent_id = "test_emo_agent_006"
    tracker.update_emotions(agent_id, event_type="ally_arrived")
    summary = tracker.get_emotion_summary(agent_id)
    assert isinstance(summary, str)
    assert len(summary) > 0
    assert "joy" in summary or "trust" in summary


@patch("src.narrative.biography.get_llm")
def test_biography_generation_with_mock_llm(mock_get_llm):
    """BiographyEngine should return LLM content when LLM is available."""
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(
        content="I am Elara, a wandering herbalist born at the edge of the Oakhaven forest. "
                "The seasons have shaped my hands and my heart — I've seen drought wither crops and storms flatten barns. "
                "My purpose is to heal and to understand the world around me before it changes beyond recognition."
    )
    mock_get_llm.return_value = mock_llm

    from src.narrative.biography import BiographyEngine
    engine = BiographyEngine()
    bio = engine.generate_biography(
        agent_id      = "bio_test_001",
        name          = "Elara",
        personality   = {
            "backstory": "A wandering herbalist.",
            "traits":    {"wise": 0.9},
            "values":    ["healing", "knowledge"],
            "fears":     ["war"]
        },
        memories      = ["Healed a wounded fox in the forest."],
        relationships = ["Trusted by Elder Maren."],
        emotions      = {k: 0.5 for k in EMOTION_KEYS},
        goals         = [{"goal": "Find rare herbs", "priority": 0.8}],
        force_regenerate = True,
    )
    assert isinstance(bio, str)
    assert len(bio) > 20
    assert "Elara" in bio or "herbalist" in bio


@patch("src.narrative.biography.get_llm")
def test_biography_fallback_when_llm_fails(mock_get_llm):
    """BiographyEngine should return a coherent fallback when LLM raises."""
    mock_get_llm.side_effect = Exception("Ollama offline")

    from src.narrative.biography import BiographyEngine
    engine = BiographyEngine()
    bio = engine.generate_biography(
        agent_id      = "bio_test_002",
        name          = "Gorren",
        personality   = {"backstory": "A retired blacksmith.", "values": ["craft"], "traits": {}, "fears": []},
        memories      = [],
        relationships = [],
        emotions      = {k: 0.5 for k in EMOTION_KEYS},
        goals         = [],
        force_regenerate = True,
    )
    assert isinstance(bio, str)
    assert "Gorren" in bio
