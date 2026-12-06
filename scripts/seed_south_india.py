from sqlalchemy import text
import h3

from auraroute.db.session import SessionLocal

SEED_STOPS = [
    {
        "name": "Bidadi Thatte Idli Corridor Stop",
        "town_name": "Bidadi",
        "state_name": "Karnataka",
        "latitude": 12.7985,
        "longitude": 77.3846,
        "signature_dish": "Plate Thatte Idli with Butter & Chutney",
        "uniqueness_summary": "Classic Bengaluru–Mysuru highway breakfast stop serving oversized steamed rice cakes.",
        "uniqueness_tags": ["morning_tiffin", "highway_stop", "pure_veg"],
        "avg_stop_minutes": 35,
        "llm_score": 4.5,
        "llm_confidence": 0.85,
    },
    {
        "name": "Maddur Tiffin & Vada Corner",
        "town_name": "Maddur",
        "state_name": "Karnataka",
        "latitude": 12.5847,
        "longitude": 77.0425,
        "signature_dish": "Maddur Vada & Filter Coffee",
        "uniqueness_summary": "Signature crisp onion-rava snack native to the Maddur belt between Bengaluru and Mysuru.",
        "uniqueness_tags": ["regional_snack", "highway_stop", "pure_veg"],
        "avg_stop_minutes": 30,
        "llm_score": 4.6,
        "llm_confidence": 0.88,
    },
    {
        "name": "Devaraja Market Heritage Tiffin Room",
        "town_name": "Mysuru",
        "state_name": "Karnataka",
        "latitude": 12.3118,
        "longitude": 76.6542,
        "signature_dish": "Masala Dosa & Decoction Coffee",
        "uniqueness_summary": "Old-city Mysuru stop ideal for a structured meal break near central heritage markets.",
        "uniqueness_tags": ["heritage_spot", "city_stop", "pure_veg"],
        "avg_stop_minutes": 50,
        "llm_score": 4.7,
        "llm_confidence": 0.86,
    },
    {
        "name": "Gundlupet Forest Edge Meals Hub",
        "town_name": "Gundlupet",
        "state_name": "Karnataka",
        "latitude": 11.8055,
        "longitude": 76.6927,
        "signature_dish": "Ragi Mudde & Saaru Meals",
        "uniqueness_summary": "Last major town meal stop before heading toward Bandipur and Wayanad.",
        "uniqueness_tags": ["ragi_specialty", "lunch_stop", "pure_veg"],
        "avg_stop_minutes": 45,
        "llm_score": 4.4,
        "llm_confidence": 0.80,
    },
    {
        "name": "Krishnagiri Highway Mango & Meals Point",
        "town_name": "Krishnagiri",
        "state_name": "Tamil Nadu",
        "latitude": 12.5186,
        "longitude": 78.2137,
        "signature_dish": "Banana Leaf South Indian Meals",
        "uniqueness_summary": "Convenient NH-44 junction stop for midday meals on the Bengaluru–Salem–Madurai corridor.",
        "uniqueness_tags": ["banana_leaf_meals", "highway_stop", "lunch_stop"],
        "avg_stop_minutes": 45,
        "llm_score": 4.3,
        "llm_confidence": 0.78,
    },
    {
        "name": "Salem Seeraga Samba Biriyani & Tiffin House",
        "town_name": "Salem",
        "state_name": "Tamil Nadu",
        "latitude": 11.6643,
        "longitude": 78.1460,
        "signature_dish": "Seeraga Samba Rice Specialty",
        "uniqueness_summary": "Aromatic short-grain rice preparation and regional sides along the NH-44 corridor.",
        "uniqueness_tags": ["regional_specialty", "lunch_stop", "highway_stop"],
        "avg_stop_minutes": 50,
        "llm_score": 4.5,
        "llm_confidence": 0.82,
    },
]


def seed_restaurants() -> None:
    insert_sql = text(
        """
        INSERT INTO restaurants (
            name,
            town_name,
            state_name,
            h3_r7,
            location,
            signature_dish,
            uniqueness_summary,
            uniqueness_tags,
            avg_stop_minutes,
            llm_score,
            llm_confidence,
            is_operational
        )
        SELECT
            :name,
            :town_name,
            :state_name,
            :h3_r7,
            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
            :signature_dish,
            :uniqueness_summary,
            :uniqueness_tags,
            :avg_stop_minutes,
            :llm_score,
            :llm_confidence,
            TRUE
        WHERE NOT EXISTS (
            SELECT 1 FROM restaurants WHERE name = :name AND town_name = :town_name
        );
        """
    )

    with SessionLocal() as db:
        for item in SEED_STOPS:
            h3_cell = h3.latlng_to_cell(item["latitude"], item["longitude"], 7)
            db.execute(
                insert_sql,
                {
                    "name": item["name"],
                    "town_name": item["town_name"],
                    "state_name": item["state_name"],
                    "h3_r7": h3_cell,
                    "lat": item["latitude"],
                    "lon": item["longitude"],
                    "signature_dish": item["signature_dish"],
                    "uniqueness_summary": item["uniqueness_summary"],
                    "uniqueness_tags": item["uniqueness_tags"],
                    "avg_stop_minutes": item["avg_stop_minutes"],
                    "llm_score": item["llm_score"],
                    "llm_confidence": item["llm_confidence"],
                },
            )
        db.commit()


if __name__ == "__main__":
    seed_restaurants()
    print("Seeded South India corridor stops idempotently.")