import os
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Dict, Any, List, Optional

logger = logging.getLogger("PostgresClient")

class PostgresSimulationManager:
    """Manages persistent structured state in PostgreSQL with an in-memory fallback for local environments without Docker."""
    
    # Class-level mock database to share state across instances in mock mode
    _mock_db: Dict[str, List[Dict[str, Any]]] = {
        "worlds": [],
        "simulation_ticks": [],
        "resources": [],
        "factions": [],
        "cities": [],
        "tech_progress": [],
        "agent_biographies": [],
        "agent_states": [],
        "generated_assets": [],
        "vr_sessions": [],
        "world_captures": [],
        "watch_sessions": []
    }
    
    def __init__(self, dsn: Optional[str] = None):
        # Retrieve credentials securely from environment variables, or construct a default DSN
        self.dsn = dsn or os.environ.get(
            "DATABASE_URL", 
            "dbname=verse_db user=postgres password=postgres host=localhost port=5432"
        )
        self.conn = None
        self.is_mock = False
        
        self.connect()

    def connect(self):
        """Attempts to establish connection with Postgres. Falls back to mock in-memory DB if unavailable."""
        try:
            self.conn = psycopg2.connect(self.dsn)
            self.conn.autocommit = True
            logger.info("Connected to PostgreSQL successfully.")
            self._init_db_schema()
        except Exception as e:
            logger.warning(
                f"Could not connect to PostgreSQL: {e}. "
                "Falling back to memory-only database mode for local simulation testing."
            )
            self.is_mock = True

    def _init_db_schema(self):
        """Initializes tables for world state, simulation, factions, cities, and technology trees."""
        if self.is_mock:
            return
            
        create_worlds_table = """
        CREATE TABLE IF NOT EXISTS worlds (
            id UUID PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            biome_type VARCHAR(50),
            gravity FLOAT DEFAULT 9.8,
            time_scale FLOAT DEFAULT 1.0,
            weather_system JSONB,
            resource_map JSONB,
            population INT DEFAULT 0,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_ticks_table = """
        CREATE TABLE IF NOT EXISTS simulation_ticks (
            tick_id BIGINT PRIMARY KEY,
            world_id UUID REFERENCES worlds(id) ON DELETE CASCADE,
            sim_time VARCHAR(50) NOT NULL,
            weather VARCHAR(20) NOT NULL,
            temperature FLOAT,
            events JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_resources_table = """
        CREATE TABLE IF NOT EXISTS resources (
            id SERIAL PRIMARY KEY,
            world_id UUID REFERENCES worlds(id) ON DELETE CASCADE,
            name VARCHAR(50) NOT NULL,
            quantity INT NOT NULL DEFAULT 0,
            regeneration_rate FLOAT DEFAULT 1.0,
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT unique_world_resource UNIQUE (world_id, name)
        );
        """
        create_factions_table = """
        CREATE TABLE IF NOT EXISTS factions (
            id VARCHAR(50) PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            treasury INT DEFAULT 0,
            active_research VARCHAR(50),
            tech_level INT DEFAULT 1,
            laws JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_cities_table = """
        CREATE TABLE IF NOT EXISTS cities (
            id VARCHAR(50) PRIMARY KEY,
            faction_id VARCHAR(50) REFERENCES factions(id) ON DELETE SET NULL,
            name VARCHAR(100) NOT NULL,
            population INT DEFAULT 0,
            resources JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_tech_progress_table = """
        CREATE TABLE IF NOT EXISTS tech_progress (
            faction_id VARCHAR(50) REFERENCES factions(id) ON DELETE CASCADE,
            tech_id VARCHAR(50) NOT NULL,
            research_points FLOAT DEFAULT 0.0,
            PRIMARY KEY (faction_id, tech_id)
        );
        """
        create_agent_biographies_table = """
        CREATE TABLE IF NOT EXISTS agent_biographies (
            agent_id VARCHAR(100) PRIMARY KEY,
            biography_text TEXT NOT NULL,
            generated_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_agent_states_table = """
        CREATE TABLE IF NOT EXISTS agent_states (
            agent_id VARCHAR(100) PRIMARY KEY,
            state_json JSONB NOT NULL,
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_generated_assets_table = """
        CREATE TABLE IF NOT EXISTS generated_assets (
            id VARCHAR(100) PRIMARY KEY,
            asset_type VARCHAR(50) NOT NULL,
            style VARCHAR(50) NOT NULL,
            seed INT NOT NULL,
            filepath VARCHAR(255) NOT NULL,
            parameters JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_vr_sessions_table = """
        CREATE TABLE IF NOT EXISTS vr_sessions (
            session_id VARCHAR(100) PRIMARY KEY,
            device_type VARCHAR(50) NOT NULL,
            status VARCHAR(20) NOT NULL,
            registered_at TIMESTAMPTZ DEFAULT NOW(),
            last_heartbeat TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_world_captures_table = """
        CREATE TABLE IF NOT EXISTS world_captures (
            capture_id VARCHAR(100) PRIMARY KEY,
            status VARCHAR(20) NOT NULL,
            resolution VARCHAR(20) NOT NULL,
            depth_algo VARCHAR(50) NOT NULL,
            splats_count INT DEFAULT 0,
            filepath VARCHAR(255),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        create_watch_sessions_table = """
        CREATE TABLE IF NOT EXISTS watch_sessions (
            watch_id VARCHAR(100) PRIMARY KEY,
            device_model VARCHAR(50) NOT NULL,
            status VARCHAR(20) NOT NULL,
            last_heart_rate INT DEFAULT 0,
            registered_at TIMESTAMPTZ DEFAULT NOW(),
            last_sync TIMESTAMPTZ DEFAULT NOW()
        );
        """
        
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(create_worlds_table)
                cursor.execute(create_ticks_table)
                cursor.execute(create_resources_table)
                cursor.execute(create_factions_table)
                cursor.execute(create_cities_table)
                cursor.execute(create_tech_progress_table)
                cursor.execute(create_agent_biographies_table)
                cursor.execute(create_agent_states_table)
                cursor.execute(create_generated_assets_table)
                cursor.execute(create_vr_sessions_table)
                cursor.execute(create_world_captures_table)
                cursor.execute(create_watch_sessions_table)
            logger.info("Database tables initialized successfully.")
        except Exception as e:
            # TODO(security): Log detailed error internally, raise generic error to user
            logger.error(f"Failed to initialize database tables: {e}")
            raise RuntimeError("Database schema initialization failed.")

    def close(self):
        if self.conn:
            self.conn.close()

    def execute_write(self, query: str, params: tuple) -> bool:
        """Executes a parameterized write query securely to prevent SQL injection."""
        if self.is_mock:
            # Simple mock write tracking is handled by specific system functions
            return True
            
        try:
            with self.conn.cursor() as cursor:
                cursor.execute(query, params)
            return True
        except Exception as e:
            logger.error(f"Database write operation failed: {e}")
            # Ensure we fail close / return False
            return False

    # --- Domain Specific Methods ---

    def save_world(self, world_id: str, name: str, biome: str, gravity: float, weather_sys: Dict[str, Any]) -> bool:
        """Saves or updates a world node in PostgreSQL."""
        if self.is_mock:
            self._mock_db["worlds"] = [
                w for w in self._mock_db["worlds"] if w["id"] != world_id
            ]
            self._mock_db["worlds"].append({
                "id": world_id, "name": name, "biome_type": biome,
                "gravity": gravity, "weather_system": weather_sys, "population": 0
            })
            return True

        query = """
        INSERT INTO worlds (id, name, biome_type, gravity, weather_system)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            biome_type = EXCLUDED.biome_type,
            gravity = EXCLUDED.gravity,
            weather_system = EXCLUDED.weather_system;
        """
        # Ensure we serialize JSON
        import json
        return self.execute_write(query, (world_id, name, biome, gravity, json.dumps(weather_sys)))

    def save_tick(self, tick_id: int, world_id: str, sim_time: str, weather: str, temp: float, events: List[Dict[str, Any]]) -> bool:
        """Saves a simulation tick record."""
        if self.is_mock:
            self._mock_db["simulation_ticks"].append({
                "tick_id": tick_id, "world_id": world_id, "sim_time": sim_time,
                "weather": weather, "temperature": temp, "events": events
            })
            return True

        import json
        query = """
        INSERT INTO simulation_ticks (tick_id, world_id, sim_time, weather, temperature, events)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (tick_id) DO NOTHING;
        """
        return self.execute_write(query, (tick_id, world_id, sim_time, weather, temp, json.dumps(events)))

    def update_resource(self, world_id: str, resource_name: str, quantity: int, regen_rate: float) -> bool:
        """Upserts a resource quantity for a world."""
        if self.is_mock:
            # Clean old matching
            self._mock_db["resources"] = [
                r for r in self._mock_db["resources"] if not (r["world_id"] == world_id and r["name"] == resource_name)
            ]
            self._mock_db["resources"].append({
                "world_id": world_id, "name": resource_name, "quantity": quantity, "regeneration_rate": regen_rate
            })
            return True

        query = """
        INSERT INTO resources (world_id, name, quantity, regeneration_rate, updated_at)
        VALUES (%s, %s, %s, %s, NOW())
        ON CONFLICT (world_id, name) DO UPDATE SET
            quantity = EXCLUDED.quantity,
            regeneration_rate = EXCLUDED.regeneration_rate,
            updated_at = NOW();
        """
        return self.execute_write(query, (world_id, resource_name, quantity, regen_rate))

    def get_world_resources(self, world_id: str) -> List[Dict[str, Any]]:
        """Retrieves resources registered to a world."""
        if self.is_mock:
            return [r for r in self._mock_db["resources"] if r["world_id"] == world_id]
            
        query = "SELECT name, quantity, regeneration_rate FROM resources WHERE world_id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (world_id,))
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to query resources: {e}")
            return []

    def save_faction(self, faction_id: str, name: str, treasury: int, active_research: Optional[str], tech_level: int, laws: Dict[str, Any]) -> bool:
        """Saves or updates a faction record in the database."""
        import json
        if self.is_mock:
            self._mock_db["factions"] = [
                f for f in self._mock_db["factions"] if f["id"] != faction_id
            ]
            self._mock_db["factions"].append({
                "id": faction_id, "name": name, "treasury": treasury,
                "active_research": active_research, "tech_level": tech_level, "laws": laws
            })
            return True

        query = """
        INSERT INTO factions (id, name, treasury, active_research, tech_level, laws)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            treasury = EXCLUDED.treasury,
            active_research = EXCLUDED.active_research,
            tech_level = EXCLUDED.tech_level,
            laws = EXCLUDED.laws;
        """
        return self.execute_write(query, (faction_id, name, treasury, active_research, tech_level, json.dumps(laws)))

    def get_faction(self, faction_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a faction record."""
        if self.is_mock:
            for f in self._mock_db["factions"]:
                if f["id"] == faction_id:
                    return f
            return None

        query = "SELECT id, name, treasury, active_research, tech_level, laws FROM factions WHERE id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (faction_id,))
                res = cursor.fetchone()
                return dict(res) if res else None
        except Exception as e:
            logger.error(f"Failed to query faction '{faction_id}': {e}")
            return None

    def save_city(self, city_id: str, faction_id: Optional[str], name: str, population: int, resources: Dict[str, Any]) -> bool:
        """Saves or updates a city record in the database."""
        import json
        if self.is_mock:
            self._mock_db["cities"] = [
                c for c in self._mock_db["cities"] if c["id"] != city_id
            ]
            self._mock_db["cities"].append({
                "id": city_id, "faction_id": faction_id, "name": name,
                "population": population, "resources": resources
            })
            return True

        query = """
        INSERT INTO cities (id, faction_id, name, population, resources)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            faction_id = EXCLUDED.faction_id,
            name = EXCLUDED.name,
            population = EXCLUDED.population,
            resources = EXCLUDED.resources;
        """
        return self.execute_write(query, (city_id, faction_id, name, population, json.dumps(resources)))

    def get_city(self, city_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a city record."""
        if self.is_mock:
            for c in self._mock_db["cities"]:
                if c["id"] == city_id:
                    return c
            return None

        query = "SELECT id, faction_id, name, population, resources FROM cities WHERE id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (city_id,))
                res = cursor.fetchone()
                return dict(res) if res else None
        except Exception as e:
            logger.error(f"Failed to query city '{city_id}': {e}")
            return None

    def update_tech_progress(self, faction_id: str, tech_id: str, research_points: float) -> bool:
        """Upserts research points for a faction's active research project."""
        if self.is_mock:
            self._mock_db["tech_progress"] = [
                t for t in self._mock_db["tech_progress"] 
                if not (t["faction_id"] == faction_id and t["tech_id"] == tech_id)
            ]
            self._mock_db["tech_progress"].append({
                "faction_id": faction_id, "tech_id": tech_id, "research_points": research_points
            })
            return True

        query = """
        INSERT INTO tech_progress (faction_id, tech_id, research_points)
        VALUES (%s, %s, %s)
        ON CONFLICT (faction_id, tech_id) DO UPDATE SET
            research_points = EXCLUDED.research_points;
        """
        return self.execute_write(query, (faction_id, tech_id, research_points))

    def get_faction_tech_progress(self, faction_id: str) -> List[Dict[str, Any]]:
        """Retrieves all technology progress logged for a faction."""
        if self.is_mock:
            return [t for t in self._mock_db["tech_progress"] if t["faction_id"] == faction_id]

        query = "SELECT tech_id, research_points FROM tech_progress WHERE faction_id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (faction_id,))
                return cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to query tech progress: {e}")
            return []

    # --- Agent Narrative & State Methods ---

    def save_biography(self, agent_id: str, biography_text: str) -> bool:
        """Saves or updates an NPC's generated biography text."""
        if self.is_mock:
            self._mock_db["agent_biographies"] = [
                b for b in self._mock_db["agent_biographies"] if b["agent_id"] != agent_id
            ]
            self._mock_db["agent_biographies"].append({
                "agent_id": agent_id, "biography_text": biography_text
            })
            return True

        query = """
        INSERT INTO agent_biographies (agent_id, biography_text, generated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (agent_id) DO UPDATE SET
            biography_text = EXCLUDED.biography_text,
            generated_at = NOW();
        """
        return self.execute_write(query, (agent_id, biography_text))

    def get_biography(self, agent_id: str) -> Optional[str]:
        """Retrieves a stored NPC biography by agent_id."""
        if self.is_mock:
            for b in self._mock_db["agent_biographies"]:
                if b["agent_id"] == agent_id:
                    return b["biography_text"]
            return None

        query = "SELECT biography_text FROM agent_biographies WHERE agent_id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (agent_id,))
                row = cursor.fetchone()
                return row["biography_text"] if row else None
        except Exception as e:
            logger.error(f"Failed to query biography for agent '{agent_id}': {e}")
            return None

    def save_agent_state(self, agent_id: str, state_json: Dict[str, Any]) -> bool:
        """Persists the full agent cognitive state as a JSON snapshot."""
        import json
        if self.is_mock:
            self._mock_db["agent_states"] = [
                s for s in self._mock_db["agent_states"] if s["agent_id"] != agent_id
            ]
            self._mock_db["agent_states"].append({
                "agent_id": agent_id, "state_json": state_json
            })
            return True

        query = """
        INSERT INTO agent_states (agent_id, state_json, updated_at)
        VALUES (%s, %s, NOW())
        ON CONFLICT (agent_id) DO UPDATE SET
            state_json = EXCLUDED.state_json,
            updated_at = NOW();
        """
        return self.execute_write(query, (agent_id, json.dumps(state_json)))

    def get_agent_state(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a persisted agent state snapshot by agent_id."""
        if self.is_mock:
            for s in self._mock_db["agent_states"]:
                if s["agent_id"] == agent_id:
                    return s["state_json"]
            return None

        query = "SELECT state_json FROM agent_states WHERE agent_id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (agent_id,))
                row = cursor.fetchone()
                return dict(row["state_json"]) if row else None
        except Exception as e:
            logger.error(f"Failed to query agent state for '{agent_id}': {e}")
            return None

    def save_generated_asset(self, asset_id: str, asset_type: str, style: str, seed: int, filepath: str, parameters: Dict[str, Any]) -> bool:
        """Saves generated asset metadata to postgres."""
        import json
        if self.is_mock:
            self._mock_db["generated_assets"] = [
                a for a in self._mock_db["generated_assets"] if a["id"] != asset_id
            ]
            self._mock_db["generated_assets"].append({
                "id": asset_id,
                "asset_type": asset_type,
                "style": style,
                "seed": seed,
                "filepath": filepath,
                "parameters": parameters,
                "created_at": "now"
            })
            return True

        query = """
        INSERT INTO generated_assets (id, asset_type, style, seed, filepath, parameters, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (id) DO UPDATE SET
            asset_type = EXCLUDED.asset_type,
            style = EXCLUDED.style,
            seed = EXCLUDED.seed,
            filepath = EXCLUDED.filepath,
            parameters = EXCLUDED.parameters,
            created_at = NOW();
        """
        return self.execute_write(query, (asset_id, asset_type, style, seed, filepath, json.dumps(parameters)))

    def get_generated_assets(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Retrieves recently generated assets metadata."""
        if self.is_mock:
            return list(reversed(self._mock_db["generated_assets"]))[:limit]

        query = "SELECT id, asset_type, style, seed, filepath, parameters, created_at FROM generated_assets ORDER BY created_at DESC LIMIT %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (limit,))
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to query generated assets: {e}")
            return []

    def save_vr_session(self, session_id: str, device_type: str, status: str) -> bool:
        """Saves or updates a VR session in PostgreSQL or mock in-memory DB."""
        import datetime
        if self.is_mock:
            # Check if session exists and update, or insert new one
            now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
            existing = None
            for sess in self._mock_db["vr_sessions"]:
                if sess["session_id"] == session_id:
                    existing = sess
                    break
            if existing:
                existing["device_type"] = device_type
                existing["status"] = status
                existing["last_heartbeat"] = now_str
            else:
                self._mock_db["vr_sessions"].append({
                    "session_id": session_id,
                    "device_type": device_type,
                    "status": status,
                    "registered_at": now_str,
                    "last_heartbeat": now_str
                })
            return True

        query = """
        INSERT INTO vr_sessions (session_id, device_type, status, last_heartbeat)
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT (session_id) DO UPDATE SET
            device_type = EXCLUDED.device_type,
            status = EXCLUDED.status,
            last_heartbeat = NOW();
        """
        return self.execute_write(query, (session_id, device_type, status))

    def get_vr_sessions(self) -> List[Dict[str, Any]]:
        """Retrieves all registered VR sessions."""
        if self.is_mock:
            return list(self._mock_db["vr_sessions"])

        query = "SELECT session_id, device_type, status, registered_at, last_heartbeat FROM vr_sessions;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to query VR sessions: {e}")
            return []

    def save_world_capture(self, capture_id: str, status: str, resolution: str, depth_algo: str, splats_count: int, filepath: Optional[str]) -> bool:
        """Saves or updates a room capture session in PostgreSQL or mock database."""
        import datetime
        if self.is_mock:
            now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
            existing = None
            for cap in self._mock_db["world_captures"]:
                if cap["capture_id"] == capture_id:
                    existing = cap
                    break
            if existing:
                existing["status"] = status
                existing["resolution"] = resolution
                existing["depth_algo"] = depth_algo
                existing["splats_count"] = splats_count
                existing["filepath"] = filepath
                existing["updated_at"] = now_str
            else:
                self._mock_db["world_captures"].append({
                    "capture_id": capture_id,
                    "status": status,
                    "resolution": resolution,
                    "depth_algo": depth_algo,
                    "splats_count": splats_count,
                    "filepath": filepath,
                    "created_at": now_str,
                    "updated_at": now_str
                })
            return True

        query = """
        INSERT INTO world_captures (capture_id, status, resolution, depth_algo, splats_count, filepath, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (capture_id) DO UPDATE SET
            status = EXCLUDED.status,
            resolution = EXCLUDED.resolution,
            depth_algo = EXCLUDED.depth_algo,
            splats_count = EXCLUDED.splats_count,
            filepath = EXCLUDED.filepath,
            updated_at = NOW();
        """
        return self.execute_write(query, (capture_id, status, resolution, depth_algo, splats_count, filepath))

    def get_world_capture(self, capture_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single world capture session."""
        if self.is_mock:
            for cap in self._mock_db["world_captures"]:
                if cap["capture_id"] == capture_id:
                    return dict(cap)
            return None

        query = "SELECT capture_id, status, resolution, depth_algo, splats_count, filepath, created_at, updated_at FROM world_captures WHERE capture_id = %s;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, (capture_id,))
                res = cursor.fetchone()
                return dict(res) if res else None
        except Exception as e:
            logger.error(f"Failed to query world capture '{capture_id}': {e}")
            return None

    def get_world_captures(self) -> List[Dict[str, Any]]:
        """Retrieves all world capture sessions."""
        if self.is_mock:
            return list(self._mock_db["world_captures"])

        query = "SELECT capture_id, status, resolution, depth_algo, splats_count, filepath, created_at, updated_at FROM world_captures ORDER BY created_at DESC;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to query world captures: {e}")
            return []

    def save_watch_session(self, watch_id: str, device_model: str, status: str, last_heart_rate: int) -> bool:
        """Saves or updates a Samsung Watch connection session."""
        import datetime
        if self.is_mock:
            now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
            existing = None
            for sess in self._mock_db["watch_sessions"]:
                if sess["watch_id"] == watch_id:
                    existing = sess
                    break
            if existing:
                existing["device_model"] = device_model
                existing["status"] = status
                existing["last_heart_rate"] = last_heart_rate
                existing["last_sync"] = now_str
            else:
                self._mock_db["watch_sessions"].append({
                    "watch_id": watch_id,
                    "device_model": device_model,
                    "status": status,
                    "last_heart_rate": last_heart_rate,
                    "registered_at": now_str,
                    "last_sync": now_str
                })
            return True

        query = """
        INSERT INTO watch_sessions (watch_id, device_model, status, last_heart_rate, last_sync)
        VALUES (%s, %s, %s, %s, NOW())
        ON CONFLICT (watch_id) DO UPDATE SET
            device_model = EXCLUDED.device_model,
            status = EXCLUDED.status,
            last_heart_rate = EXCLUDED.last_heart_rate,
            last_sync = NOW();
        """
        return self.execute_write(query, (watch_id, device_model, status, last_heart_rate))

    def get_watch_sessions(self) -> List[Dict[str, Any]]:
        """Retrieves all registered watch sessions."""
        if self.is_mock:
            return list(self._mock_db["watch_sessions"])

        query = "SELECT watch_id, device_model, status, last_heart_rate, registered_at, last_sync FROM watch_sessions ORDER BY registered_at DESC;"
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query)
                rows = cursor.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Failed to query watch sessions: {e}")
            return []

