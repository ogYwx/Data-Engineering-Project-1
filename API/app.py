from flask import Flask, request, jsonify
from sqlalchemy import create_engine, text
import json
import logging
from datetime import datetime
import subprocess
import sys
import os

# maak de Flask applicatie
app = Flask(__name__)

# maak logs map en bijhorende bestanden aan
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR = os.path.join(BASE_DIR, 'logs')
STATS_FILE = os.path.join(BASE_DIR, 'logs', 'api_stats.json')
os.makedirs(LOGS_DIR, exist_ok=True)

# logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOGS_DIR, 'api.log')),
        logging.StreamHandler()
    ]
)

app.logger.info("API wordt gestart...")

def get_engine():
    """Maak verbinding met de database via connection_string.json"""

    script_dir = os.path.dirname(os.path.abspath(__file__))

    json_path = os.path.join(script_dir, '..', 'DWH', 'connection_string.json')
    json_path = os.path.normpath(json_path)
    
    print(f"Zoeken naar: {json_path}")
    
    if not os.path.exists(json_path):
        print(f"Bestand niet gevonden!")
        print(f"Huidige map: {os.getcwd()}")
        print(f"Bestanden in DWH map:")
        dwh_path = os.path.join(script_dir, '..', 'DWH')
        if os.path.exists(dwh_path):
            print(os.listdir(dwh_path))
        raise FileNotFoundError(f"Kan connection_string.json niet vinden op {json_path}")
    
    with open(json_path, 'r') as file:
        data = json.load(file)
    
    print(f"Verbinding maken met database...")
    return create_engine(data["connection_string"])

def update_api_stats(endpoint, duration_ms, success=True):
    """update statistieken voor een endpoint"""
    stats = {}
    
    # zorg dat de logs map bestaat
    os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)
    
    # lees bestaande stats indien bestand bestaat
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, 'r', encoding='utf-8') as f:
                stats = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            stats = {}
    
    if endpoint not in stats:
        stats[endpoint] = {
            "count": 0,
            "errors": 0,
            "total_duration_ms": 0,
            "max_duration_ms": 0,
            "min_duration_ms": None
        }
    
    stats[endpoint]["count"] += 1
    if not success:
        stats[endpoint]["errors"] += 1
    
    stats[endpoint]["total_duration_ms"] += duration_ms
    if duration_ms > stats[endpoint]["max_duration_ms"]:
        stats[endpoint]["max_duration_ms"] = duration_ms
    if stats[endpoint]["min_duration_ms"] is None or duration_ms < stats[endpoint]["min_duration_ms"]:
        stats[endpoint]["min_duration_ms"] = duration_ms
    
    # schrijf weg naar bestand
    try:
        with open(STATS_FILE, 'w', encoding='utf-8') as f:
            json.dump(stats, f, indent=2)
    except Exception as e:
        app.logger.error(f"Kon statistieken niet wegschrijven: {e}")

def get_api_stats():
    """haal statistieken op"""
    if os.path.exists(STATS_FILE):
        with open(STATS_FILE, 'r') as f:
            stats = json.load(f)
        
        # bereken gemiddelden
        for endpoint, data in stats.items():
            data["avg_duration_ms"] = round(data["total_duration_ms"] / data["count"], 2)
            data["error_rate"] = round(data["errors"] / data["count"] * 100, 2)
        
        return stats
    return {}

@app.before_request
def log_request_start():
    request.start_time = datetime.now()
    app.logger.info(f"REQUEST: {request.method} {request.path} - args: {dict(request.args)}")

@app.after_request
def log_request_end(response):
    duration = datetime.now() - request.start_time
    duration_ms = duration.total_seconds() * 1000
    
    app.logger.info(f"RESPONSE: {response.status_code} - duration: {duration.total_seconds():.4f}s")
    
    # update statistieken (behalve voor health en stats endpoints)
    if request.path not in ['/health', '/api/stats'] and not request.path.startswith('/static'):
        update_api_stats(request.path, duration_ms, response.status_code < 400)
    
    return response

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        "status": "ok",
        "message": "API is running",
        "timestamp": datetime.now().isoformat()
    })

@app.route('/api/countingpoints/<string:name>/total', methods=['GET'])
def get_total_cyclists_since(name):
    """
    Geeft totaal aantal fietsers voor een telpaal sinds een bepaalde periode
    Query parameter: period = day, week, month, year
    """
    period = request.args.get('period', 'day')
    
    # validatie
    if period not in ['day', 'week', 'month', 'year']:
        return jsonify({
            "error": "Ongeldige periode. Gebruik: day, week, month, year"
        }), 400
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(
                text("EXEC GetTotaalFietsersSinds :name, :period"),
                {"name": name, "period": period}
            )
            row = result.fetchone()
            
            if not row:
                return jsonify({
                    "error": f"Geen data gevonden voor telpaal: {name}"
                }), 404
            
            # zet de row om naar een dictionary
            columns = result.keys()
            data = dict(zip(columns, row))
            
            return jsonify({
                "counting_point": name,
                "period": period,
                "since_date": str(row.start_date) if hasattr(row, 'start_date') else str(row[2]),
                "current_date": str(row.report_date) if hasattr(row, 'report_date') else str(row[3]),
                "total_cyclists": row.total_cyclists if hasattr(row, 'total_cyclists') else row[0]
            }), 200
            
    except Exception as e:
        app.logger.error(f"Error in get_total_cyclists_since: {str(e)}")
        return jsonify({"error": str(e)}), 500
    
@app.route('/api/countingpoints/<string:name>/total/<string:date>', methods=['GET'])
def get_total_cyclists_on_date(name, date):
    """
    Geeft totaal aantal fietsers voor een telpaal op een specifieke datum
    Datum formaat: YYYY-MM-DD
    """
    # valideer datum formaat
    try:
        datetime.strptime(date, '%Y-%m-%d')
    except ValueError:
        return jsonify({"error": "Ongeldige datum. Gebruik formaat: YYYY-MM-DD"}), 400
    
    # controleer of datum niet in de toekomst ligt
    if date > datetime.now().strftime('%Y-%m-%d'):
        return jsonify({"error": "Datum ligt in de toekomst, alleen historische data beschikbaar"}), 400
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(
                text("EXEC GetTotaalFietsersOpDatum :name, :date"),
                {"name": name, "date": date}
            )
            row = result.fetchone()
            
            if not row:
                return jsonify({
                    "error": f"Geen data gevonden voor {name} op {date}"
                }), 404
            
            columns = result.keys()
            data = dict(zip(columns, row))
            
            return jsonify({
                "counting_point": row.counting_point_name if hasattr(row, 'counting_point_name') else row[2],
                "date": str(row.query_date) if hasattr(row, 'query_date') else str(row[1]),
                "day_name": row.dutch_dayname_of_week if hasattr(row, 'dutch_dayname_of_week') else row[3],
                "total_cyclists": row.total_cyclists if hasattr(row, 'total_cyclists') else row[0]
            }), 200
            
    except Exception as e:
        app.logger.error(f"Error in get_total_cyclists_on_date: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/weatherstations/<string:name>/wind/<string:date>', methods=['GET'])
def get_wind_data(name, date):
    """
    Geeft windsnelheid en windstoten voor een weerstation op een specifieke datum
    """
    # valideer datum formaat
    try:
        datetime.strptime(date, '%Y-%m-%d')
    except ValueError:
        return jsonify({"error": "Ongeldige datum. Gebruik formaat: YYYY-MM-DD"}), 400
    
    # controleer of datum niet in de toekomst ligt
    if date > datetime.now().strftime('%Y-%m-%d'):
        return jsonify({"error": "Datum ligt in de toekomst, alleen historische data beschikbaar"}), 400
    
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(
                text("EXEC GetWindData :name, :date"),
                {"name": name, "date": date}
            )
            row = result.fetchone()
            
            if not row:
                return jsonify({
                    "error": f"Geen winddata gevonden voor {name} op {date}"
                }), 404
            
            columns = result.keys()
            data = dict(zip(columns, row))
            
            return jsonify({
                "weather_station": row.weather_station_name if hasattr(row, 'weather_station_name') else row[3],
                "date": str(row.measured_date) if hasattr(row, 'measured_date') else str(row[2]),
                "wind_speed_10m": float(row.WindSpeed10m) if hasattr(row, 'WindSpeed10m') else float(row[0]),
                "wind_gusts_speed": float(row.WindGustsSpeed) if hasattr(row, 'WindGustsSpeed') else float(row[1]),
                "unit": "m/s"
            }), 200
            
    except Exception as e:
        app.logger.error(f"Error in get_wind_data: {str(e)}")
        return jsonify({"error": str(e)}), 500
    
@app.route('/api/bluebikes/stats', methods=['GET'])
def get_bluebike_stats():
    """
    Geeft min en max beschikbare fietsen per station over de laatste 7 dagen
    """
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("EXEC GetBlueBikesStats"))
            
            stations = []
            for row in result:
                stations.append({
                    "station_name": row[0],
                    "min_bikes_available": row[1],
                    "max_bikes_available": row[2],
                    "since_date": str(row[3]),
                    "current_date": str(row[4])
                })
            
            return jsonify({
                "stations": stations,
                "total_stations": len(stations),
                "period": "last_7_days"
            }), 200
            
    except Exception as e:
        app.logger.error(f"Error in get_bluebike_stats: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_api_statistics():
    """
    Geeft statistieken over API gebruik (aantal requests, responstijden, etc.)
    """
    stats = get_api_stats()
    return jsonify(stats), 200

@app.route('/api/dwh/update', methods=['POST'])
def force_dwh_update():
    """
    Forceert een update van alle gegevens in de DWH
    """
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        dwh_dir = os.path.dirname(current_dir)  # Ga één map omhoog naar de hoofdmap
        
        # Optie 1: update_db.py staat in de DWH map
        script_path = os.path.join(dwh_dir, 'DWH', 'update_db.py')
        
        if not os.path.exists(script_path):
            return jsonify({
                "status": "error",
                "message": f"update_db.py niet gevonden op {script_path}"
            }), 500
        
        app.logger.info(f"Start DWH update via {script_path}")
        
        # Voer het script uit
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=300
        )
        
        # Log de output
        if result.stdout:
            app.logger.info(f"Script output: {result.stdout}")
        if result.stderr:
            app.logger.warning(f"Script stderr: {result.stderr}")
        
        # Check of het script succesvol was
        if result.returncode == 0:
            return jsonify({
                "status": "success",
                "message": "DWH update completed",
                "output": result.stdout[-1000:],
                "timestamp": datetime.now().isoformat()
            }), 200
        else:
            return jsonify({
                "status": "error",
                "message": f"DWH update failed with code {result.returncode}",
                "error": result.stderr[-1000:],
                "timestamp": datetime.now().isoformat()
            }), 500
        
    except subprocess.TimeoutExpired:
        app.logger.error("DWH update timed out after 300 seconds")
        return jsonify({
            "status": "error",
            "message": "DWH update timed out after 5 minutes",
            "timestamp": datetime.now().isoformat()
        }), 500
        
    except Exception as e:
        app.logger.error(f"DWH update failed: {str(e)}")
        return jsonify({
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat()
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)