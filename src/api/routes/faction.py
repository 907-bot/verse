import logging
from fastapi import APIRouter, HTTPException
from src.database.postgres_client import PostgresSimulationManager
from src.civilization.civ_coordinator import CivilizationCoordinator
from src.civilization.tech_tree import TechnologyTree

logger = logging.getLogger("API.Faction")
router = APIRouter(prefix="/faction", tags=["Factions"])


def _db() -> PostgresSimulationManager:
    return PostgresSimulationManager()


@router.get("/{faction_id}", summary="Get faction overview")
def get_faction(faction_id: str):
    """
    Returns treasury, tech level, active research, and current laws for a faction.
    """
    try:
        db      = _db()
        faction = db.get_faction(faction_id)
        if faction is None:
            raise HTTPException(status_code=404, detail=f"Faction '{faction_id}' not found.")
        return {"status": "ok", "faction": faction}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get faction '{faction_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Could not retrieve faction: {e}")


@router.get("/{faction_id}/techs", summary="Get faction technology status")
def get_faction_techs(faction_id: str):
    """
    Returns all technologies with their research progress, unlock status,
    and whether they are currently researchable.
    """
    try:
        db        = _db()
        faction   = db.get_faction(faction_id)
        if faction is None:
            raise HTTPException(status_code=404, detail=f"Faction '{faction_id}' not found.")

        tech_tree = TechnologyTree()
        progress  = db.get_faction_tech_progress(faction_id)
        prog_map  = {p["tech_id"]: p["research_points"] for p in progress}

        # Build unlocked list
        unlocked = [
            tid for tid, tech in tech_tree.technologies.items()
            if prog_map.get(tid, 0.0) >= tech.cost
        ]

        result = []
        for tech_id, tech in tech_tree.technologies.items():
            points = prog_map.get(tech_id, 0.0)
            result.append({
                "tech_id":        tech_id,
                "name":           tech.name,
                "cost":           tech.cost,
                "research_points": points,
                "unlocked":       tech_id in unlocked,
                "can_research":   tech_tree.can_research(tech_id, unlocked),
                "prerequisites":  tech.prerequisites,
                "modifiers":      tech.modifiers,
            })

        modifiers = tech_tree.get_accumulated_modifiers(unlocked)
        return {
            "status":    "ok",
            "faction_id": faction_id,
            "techs":     result,
            "active_modifiers": modifiers,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get techs for faction '{faction_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Could not retrieve tech tree: {e}")


@router.post("/{faction_id}/epoch", summary="Manually trigger a civilization epoch tick")
def run_faction_epoch(faction_id: str):
    """
    Fires one full cabinet decision cycle (Science, Government, Trade, Military)
    for the given faction and returns the epoch summary.
    """
    try:
        db      = _db()
        faction = db.get_faction(faction_id)
        if faction is None:
            raise HTTPException(status_code=404, detail=f"Faction '{faction_id}' not found.")

        coord   = CivilizationCoordinator(faction_id, faction["name"])
        summary = coord.tick_epoch()
        return {"status": "ok", "epoch_summary": summary}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Epoch tick failed for faction '{faction_id}': {e}")
        raise HTTPException(status_code=500, detail=f"Epoch tick failed: {e}")
