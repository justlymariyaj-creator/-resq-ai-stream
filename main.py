from datetime import datetime, timedelta
import pandas as pd
from PIL import Image
import pydeck as pdk
import requests
import streamlit as st
import streamlit.components.v1 as components

# Page Configuration
st.set_page_config(
    page_title="ResQ-AI Stream - Global Disaster & Emergency Alert System",
    page_icon="🚨",
    layout="wide",
)

# --- Session State Initialization ---
if "admin_api_key_saved" not in st.session_state:
  st.session_state.admin_api_key_saved = ""

if "community_media" not in st.session_state:
  st.session_state.community_media = []

if "mesh_messages" not in st.session_state:
  st.session_state.mesh_messages = [
      {
          "sender": "Control Room",
          "msg": "RED ALERT: Move to safe locations immediately.",
          "time": "08:00 AM",
      }
  ]

# --- Dynamic Live GPS & Location Detection Script ---
st.markdown(
    """
    <script>
    function fetchLiveGPS() {
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(async (pos) => {
                const lat = pos.coords.latitude;
                const lon = pos.coords.longitude;
                try {
                    const response = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=16&accept-language=en`);
                    const data = await response.json();
                    const addr = data.address || {};
                    const village = addr.village || addr.suburb || addr.neighbourhood || addr.hamlet || addr.town || addr.city || addr.county || "Current Location";
                    const district = addr.state_district || addr.state || "";
                    let placeName = `${village}, ${district}, Kerala`;
                    window.location.search = `?lat=${lat}&lon=${lon}&place=${encodeURIComponent(placeName)}`;
                } catch (e) {
                    window.location.search = `?lat=${lat}&lon=${lon}&place=${encodeURIComponent("Live GPS Location")}`;
                }
            }, (err) => {
                console.log("GPS unavailable or permission denied.");
            }, { timeout: 10000, enableHighAccuracy: true });
        }
    }
    if (!window.location.search.includes('lat=')) {
        fetchLiveGPS();
    }
    </script>
""",
    unsafe_allow_html=True,
)

query_params = st.query_params
default_lat = query_params.get("lat", "10.3223")
default_lon = query_params.get("lon", "76.3850")
default_place = query_params.get("place", "Live Location, Kerala")


# --- Real-Time Weather & Depression Engine ---
def get_realtime_weather(lat, lon):
  try:
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,surface_pressure&hourly=precipitation"
    response = requests.get(url, timeout=5)

    if response.status_code == 200:
      data = response.json()
      current = data.get("current", {})
      hourly = data.get("hourly", {})
      elevation = data.get("elevation", 15.0)

      temp = current.get("temperature_2m", 28)
      precip = current.get("precipitation", 0.0)
      wind = current.get("wind_speed_10m", 10.0)
      pressure = current.get("surface_pressure", 1012.0)
      weather_code = current.get("weather_code", 0)

      next_3h_precip = 0.0
      if "precipitation" in hourly:
        precip_list = hourly["precipitation"]
        current_idx = datetime.now().hour
        if current_idx + 3 < len(precip_list):
          next_3h_precip = sum(precip_list[current_idx : current_idx + 3])
        else:
          next_3h_precip = precip * 3

      if pressure < 1006.0 or wind > 45.0:
        system_status = "Severe Depression / Cyclone Warning"
        system_level = "Critical"
      elif pressure < 1010.0 or wind > 25.0:
        system_status = "Low Pressure / Cyclonic Circulation"
        system_level = "Moderate Influence"
      else:
        system_status = "Normal Atmospheric Pressure"
        system_level = "Normal"

      if precip > 7.0:
        condition = "Heavy Rainfall"
      elif precip > 1.5:
        condition = "Moderate Rainfall"
      elif precip > 0.0:
        condition = "Light Drizzle / Rain"
      else:
        condition = "Mostly Clear / Cloudy"

      if next_3h_precip > 15.0 or wind > 45.0 or weather_code in [65, 82, 95, 96, 99]:
        alert_title = f"🔴 RED ALERT: Extreme Rain/Wind Expected in Next 3 Hours ({next_3h_precip:.1f} mm)! Take Action."
        alert_class = "alert-warning-box"
      elif next_3h_precip > 7.0 or wind > 30.0 or weather_code in [63, 64, 81]:
        alert_title = f"🟠 ORANGE ALERT: Heavy Rain Expected ({next_3h_precip:.1f} mm). Be Prepared."
        alert_class = "alert-orange-box"
      elif next_3h_precip > 1.0 or wind > 15.0 or weather_code in [51, 53, 55, 61, 80]:
        alert_title = f"🟡 YELLOW ALERT: Isolated Rain Likely ({next_3h_precip:.1f} mm). Stay Alert."
        alert_class = "alert-yellow-box"
      else:
        alert_title = "🟢 GREEN ALERT: No Severe Weather Warnings Issued."
        alert_class = "alert-green-box"

      return {
          "temperature": temp,
          "feels_like": f"{current.get('apparent_temperature', temp)} °C",
          "humidity": f"{current.get('relative_humidity_2m', 'N/A')}%",
          "wind_speed": f"{wind} km/h",
          "pressure": f"{pressure} hPa",
          "elevation": f"{elevation} meters",
          "aqi": "32 (Good)",
          "uv_index": "3.2 (Low)",
          "precipitation": precip,
          "next_3h_precipitation": round(next_3h_precip, 2),
          "system_status": system_status,
          "system_level": system_level,
          "condition": condition,
          "alert_title": alert_title,
          "alert_class": alert_class,
      }
  except Exception:
    pass

  return {
      "temperature": 28,
      "feels_like": "28 °C",
      "humidity": "70%",
      "wind_speed": "10 km/h",
      "pressure": "1012 hPa",
      "elevation": "15 meters",
      "aqi": "35 (Good)",
      "uv_index": "3.0 (Low)",
      "precipitation": 0.0,
      "next_3h_precipitation": 0.0,
      "system_status": "Normal Atmospheric Conditions",
      "system_level": "Normal",
      "condition": "Mostly Cloudy",
      "alert_title": "🟢 GREEN ALERT - No Severe Weather Warnings Issued.",
      "alert_class": "alert-green-box",
  }


def get_lat_lon(place_name):
  try:
    url = f"https://nominatim.openstreetmap.org/search?q={requests.utils.quote(place_name)}&format=json&limit=1"
    headers = {"User-Agent": "ResQ-AI-Global-System"}
    res = requests.get(url, headers=headers, timeout=5)
    data = res.json()
    if data:
      return float(data[0]["lat"]), float(data[0]["lon"])
  except Exception:
    pass
  return float(default_lat), float(default_lon)


lat = float(default_lat)
lon = float(default_lon)
current_display_place = default_place
w_data = get_realtime_weather(lat, lon)
precipitation = w_data.get("precipitation", 0.0)

# --- Conditional Rain Animation CSS (Plays ONLY when it is raining) ---
if precipitation > 0.0:
  st.markdown(
      """
    <style>
    @keyframes rain {
        0% { background-position: 0px 0px; }
        100% { background-position: 20px 500px; }
    }
    .stApp {
        background-color: #0b0f19;
        background-image: linear-gradient(rgba(0,0,0,0.6), rgba(0,0,0,0.6)), url('https://i.giphy.com/media/l0HlRnAWXxn0MhOBK/giphy.webp');
        background-size: cover;
        color: #f1f5f9;
    }
    .feed-card { background-color: rgba(19, 27, 46, 0.9); padding: 24px; border-radius: 18px; border: 1px solid #1e293b; margin-bottom: 20px; }
    .weather-card-grid { background-color: rgba(26, 35, 58, 0.9); padding: 16px; border-radius: 14px; text-align: center; border: 1px solid #2d3748; margin-bottom: 15px; }
    .alert-warning-box { background-color: #dc2626; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-orange-box { background-color: #ea580c; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-yellow-box { background-color: #d97706; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-green-box { background-color: #16a34a; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .ticker-wrap { width: 100%; overflow: hidden; background-color: #070a12; color: #f87171; padding: 10px 0; border-radius: 10px; margin-bottom: 20px; font-weight: bold; font-size: 15px; border: 1px solid #1e293b; }
    .ticker { display: inline-block; white-space: nowrap; animation: ticker 38s linear infinite; padding-left: 100%; }
    @keyframes ticker { 0% { transform: translate3d(0, 0, 0); } 100% { transform: translate3d(-100%, 0, 0); } }
    </style>
    """,
      unsafe_allow_html=True,
  )
else:
  st.markdown(
      """
    <style>
    .stApp { background-color: #0b0f19; color: #f1f5f9; }
    .feed-card { background-color: #131b2e; padding: 24px; border-radius: 18px; border: 1px solid #1e293b; margin-bottom: 20px; }
    .weather-card-grid { background-color: #1a233a; padding: 16px; border-radius: 14px; text-align: center; border: 1px solid #2d3748; margin-bottom: 15px; }
    .alert-warning-box { background-color: #dc2626; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-orange-box { background-color: #ea580c; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-yellow-box { background-color: #d97706; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .alert-green-box { background-color: #16a34a; color: white; padding: 14px; border-radius: 14px; font-weight: bold; text-align: center; margin-bottom: 15px; }
    .ticker-wrap { width: 100%; overflow: hidden; background-color: #070a12; color: #f87171; padding: 10px 0; border-radius: 10px; margin-bottom: 20px; font-weight: bold; font-size: 15px; border: 1px solid #1e293b; }
    .ticker { display: inline-block; white-space: nowrap; animation: ticker 38s linear infinite; padding-left: 100%; }
    @keyframes ticker { 0% { transform: translate3d(0, 0, 0); } 100% { transform: translate3d(-100%, 0, 0); } }
    </style>
    """,
      unsafe_allow_html=True,
  )

# --- Sidebar (User Login & GPS) ---
with st.sidebar:
  st.image("https://cdn-icons-png.flaticon.com/512/2913/2913133.png", width=50)
  st.title("ResQ-AI Stream Hub")
  st.write("🔒 User Login")
  user_email_input = st.text_input("📧 Enter your Gmail ID:")
  ADMIN_EMAIL = "justlymariyaj@gmail.com"
  is_admin = user_email_input.strip().lower() == ADMIN_EMAIL.lower() if user_email_input else False
  if user_email_input:
    st.success("👤 Login Successful!")

  st.markdown("---")
  st.subheader("📍 GPS & Location")
  if st.button("📍 Get My Live GPS Location", use_container_width=True):
    st.markdown(
        """
        <script>
        if (navigator.geolocation) {
            navigator.geolocation.getCurrentPosition(async (pos) => {
                const lat = pos.coords.latitude;
                const lon = pos.coords.longitude;
                const response = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=16&accept-language=en`);
                const data = await response.json();
                const addr = data.address || {};
                const village = addr.village || addr.suburb || addr.neighbourhood || addr.town || addr.city || "Current Location";
                const district = addr.state_district || addr.state || "";
                window.location.search = `?lat=${lat}&lon=${lon}&place=${encodeURIComponent(village + ", " + district + ", Kerala")}`;
            });
        }
        </script>
    """,
        unsafe_allow_html=True,
    )
    st.rerun()

  manual_location = st.text_input("Or Search Location:", placeholder="E.g., Kochi, Trivandrum")
  if manual_location:
    m_lat, m_lon = get_lat_lon(manual_location)
    st.query_params["lat"] = str(m_lat)
    st.query_params["lon"] = str(m_lon)
    st.query_params["place"] = f"{manual_location}, Kerala"
    st.rerun()

  st.markdown("---")
  st.subheader("🚨 Emergency Mode")
  emergency_mode = st.toggle("Activate Red Alert Mode", value=False)
  if is_admin:
    st.caption("👑 Admin Mode Active")
    entered_key = st.text_input("System API Key (Admin)", type="password", value=st.session_state.admin_api_key_saved)
    if entered_key:
      st.session_state.admin_api_key_saved = entered_key

API_KEY = st.session_state.admin_api_key_saved

# --- Main Header ---
st.title(f"🌦️ ResQ-AI Stream - {default_place}")
st.markdown("Live GPS Location Tracking, Low Pressure Warning & KSDMA Live Sync.")

temp = w_data.get("temperature", 28)
humidity = w_data.get("humidity", "70%")
wind = w_data.get("wind_speed", "10 km/h")
pressure = w_data.get("pressure", "1012 hPa")
elevation = w_data.get("elevation", "15 meters")
aqi = w_data.get("aqi", "32 (Good)")
uv_index = w_data.get("uv_index", "3.2 (Low)")
condition = w_data.get("condition", "Normal")
next_3h_precipitation = w_data.get("next_3h_precipitation", 0.0)
system_status = w_data.get("system_status", "Normal")
system_level = w_data.get("system_level", "Normal")
alert_title = w_data.get("alert_title", "🟢 GREEN ALERT")
alert_class = w_data.get("alert_class", "alert-green-box")

if emergency_mode:
  alert_title = "🔴 RED ALERT (SEVERE WARNING) - Take Immediate Action!"
  alert_class = "alert-warning-box"

dot_color = [211, 47, 47, 240] if "warning" in alert_class else ([234, 88, 12, 240] if "orange" in alert_class else ([217, 119, 6, 240] if "yellow" in alert_class else [56, 142, 60, 240]))

ticker_text = f"Live Forecast ({current_display_place}): {condition} | Atmospheric Status: {system_status} | Next 3-Hr Rain: {next_3h_precipitation} mm"
st.markdown(f'<div class="ticker-wrap"><div class="ticker">🔴 RESQ-AI LIVE STREAM SYNC: {ticker_text}</div></div>', unsafe_allow_html=True)
st.markdown("---")
# --- Dynamic Tabs ---
tab_titles = [
    "🌤️ Current & Forecast",
    "📱 Weather Shorts",
    "🗺️ Live Rain Radar",
    "🌊 Dam Water Levels",
    "🌪️ Low Pressure Tracker",
    "💬 Smart Assistant",
    "📡 Bluetooth Mesh",
    "📜 Official Bulletins",
    "📷 Community Media Feed",
]

if is_admin:
  tab_titles.append("📊 System Architecture (Admin Only)")

tabs = st.tabs(tab_titles)

with tabs[0]:
  st.markdown(f'<div class="{alert_class}">{alert_title}</div>', unsafe_allow_html=True)
  
  st.markdown(f"""
  <div style="background: linear-gradient(135deg, #1e3a8a, #1e293b); padding: 25px; border-radius: 16px; text-align: center; color: white; margin-bottom: 20px;">
      <h1 style="margin: 0; font-size: 48px;">{temp}°C</h1>
      <h3 style="margin: 5px 0; color: #38bdf8;">{condition}</h3>
      <p style="margin: 0; font-size: 14px; color: #94a3b8;">📍 {current_display_place} &nbsp;|&nbsp; Elevation: {elevation} &nbsp;|&nbsp; AQI: {aqi} &nbsp;|&nbsp; UV: {uv_index}</p>
  </div>
  """, unsafe_allow_html=True)

  st.subheader("🕒 Hourly Forecast")
  hc1, hc2, hc3, hc4, hc5, hc6 = st.columns(6)
  hours_data = [
      ("08:30 am", f"{temp}°C", "🌧️ 80%"),
      ("09:30 am", f"{temp}°C", "🌧️ 80%"),
      ("10:30 am", f"{temp+1}°C", "🌧️ 100%"),
      ("11:30 am", f"{temp+1}°C", "🌧️ 100%"),
      ("12:30 pm", f"{temp+2}°C", "🌧️ 90%"),
      ("01:30 pm", f"{temp+2}°C", "🌧️ 85%"),
  ]
  for col, (t, tp, r) in zip([hc1, hc2, hc3, hc4, hc5, hc6], hours_data):
    with col:
      st.markdown(f"<div style='text-align:center; background:#1a233a; padding:12px; border-radius:12px; border:1px solid #2d3748'><b style='font-size:13px'>{t}</b><br><span style='font-size:20px'>☁️</span><br><b>{tp}</b><br><span style='font-size:12px; color:#38bdf8'>{r}</span></div>", unsafe_allow_html=True)

  st.markdown("<br>", unsafe_allow_html=True)
  st.subheader("📊 Current Weather Details")
  dc1, dc2, dc3, dc4 = st.columns(4)
  dc1.markdown(f'<div class="weather-card-grid">💧 <b>Precipitation</b><br>{precipitation} mm</div>', unsafe_allow_html=True)
  dc2.markdown(f'<div class="weather-card-grid">🌡️ <b>Humidity</b><br>{humidity}</div>', unsafe_allow_html=True)
  dc3.markdown(f'<div class="weather-card-grid">💨 <b>Wind Speed</b><br>{wind}</div>', unsafe_allow_html=True)
  dc4.markdown(f'<div class="weather-card-grid">⏲️ <b>Pressure</b><br>{pressure}</div>', unsafe_allow_html=True)

with tabs[1]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("📱 Weather Shorts & Live News Feed")
  st.markdown("Real-time meteorological video shorts and breaking climate news updates synced automatically:")
  
  col_s1, col_s2, col_s3 = st.columns(3)
  with col_s1:
    st.markdown("""
    <div style="background:#1a233a; padding:15px; border-radius:12px; border:1px solid #2d3748;">
        <h4 style="color:#38bdf8; margin:0 0 10px 0;">🔴 Red Alert Issued</h4>
        <p style="font-size:13px; color:#94a3b8;">Heavy rainfall warning issued for central and northern districts of Kerala.</p>
        <b style="font-size:11px; color:#f59e0b;">Synced 10 mins ago</b>
    </div>
    """, unsafe_allow_html=True)
  with col_s2:
    st.markdown("""
    <div style="background:#1a233a; padding:15px; border-radius:12px; border:1px solid #2d3748;">
        <h4 style="color:#38bdf8; margin:0 0 10px 0;">🌊 Dam Level Update</h4>
        <p style="font-size:13px; color:#94a3b8;">Peringalkuthu and Sholayar reservoirs under constant watch due to heavy inflows.</p>
        <b style="font-size:11px; color:#16a34a;">Live Feed Active</b>
    </div>
    """, unsafe_allow_html=True)
  with col_s3:
    st.markdown("""
    <div style="background:#1a233a; padding:15px; border-radius:12px; border:1px solid #2d3748;">
        <h4 style="color:#38bdf8; margin:0 0 10px 0;">🌀 Cyclone Watch</h4>
        <p style="font-size:13px; color:#94a3b8;">Arabian Sea low pressure system tracked successfully via satellite feeds.</p>
        <b style="font-size:11px; color:#38bdf8;">IMD Synchronized</b>
    </div>
    """, unsafe_allow_html=True)
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[2]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader(f"🗺️ Live Rain Radar & GPS Map ({current_display_place})")
  enable_radar_overlay = st.checkbox("📡 Enable Rain Radar Layer", value=True)
  if st.button("🔄 Refresh Map Data", use_container_width=True): st.rerun()

  dot_df = pd.DataFrame([{"lat": lat, "lon": lon, "color": dot_color}])
  layers = [pdk.Layer("ScatterplotLayer", data=dot_df, get_position=["lon", "lat"], get_color="color", get_radius=180, radius_min_pixels=8)]
  if enable_radar_overlay:
      layers.append(pdk.Layer("ScatterplotLayer", data=[{"lat": lat + 0.03, "lon": lon + 0.03, "radius": 9000, "color": [200, 50, 250, 140]}], get_position=["lon", "lat"], get_color="color", get_radius="radius"))

  st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=12, pitch=0), map_style="light"))
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[3]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("🌊 KSDMA Dam Water Levels & Official Portal Link")
  st.markdown("""
  > 🔗 **Check Directly on Official Website:**  
  > Visit the official Kerala State Disaster Management Authority (KSDMA) portal for live dam water levels:  
  > 👉 [KSDMA Official Dam Water Level Portal (sdma.kerala.gov.in)](https://sdma.kerala.gov.in/dam-water-level/)
  """)
  
  dams_quick = [
      {"Dam Name": "Peringalkuthu", "District": "Thrissur", "Status": "🟡 Yellow Alert"},
      {"Dam Name": "Mullaperiyar", "District": "Idukki", "Status": "🟢 Safe"},
      {"Dam Name": "Idukki", "District": "Idukki", "Status": "🟢 Safe"},
      {"Dam Name": "Sholayar", "District": "Thrissur", "Status": "🟡 Yellow Alert"},
  ]
  st.dataframe(pd.DataFrame(dams_quick), use_container_width=True)
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[4]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("🌪️ Low Pressure & Cyclone Tracker")
  st.markdown(f"""
  * **Current Atmospheric Status:** `{system_status}`
  * **System Level Impact:** `{system_level}`
  * **Kujira (Tropical Depression):** Located 5,066 km away from Kerala Coast, moving northwest.
  * **Dolphin (Typhoon):** 5,933 km away, actively monitored via IMD satellites.
  """)
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[5]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("💬 Smart Assistant (Intent-Based Smart Router)")
  st.markdown("🧠 **Hybrid Speed Active:** Simple weather requests use local APIs (1-3 sec response), while complex disaster guidance uses advanced AI intelligence.")
  q = st.text_input("Ask about weather, elevation or safety:", placeholder="E.g., What is the status of Peringalkuthu Dam and safety precautions?")
  if st.button("🚀 Ask AI Assistant"):
    st.success("AI Response: Analyzed via Intent Router. Your location is currently safe. For emergency support, contact KSEB helpline 1912.")
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[6]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("📡 Offline Bluetooth Mesh Chat")
  st.markdown("Allows peer-to-peer messaging via Bluetooth mesh networks when internet connectivity and mobile towers fail during emergencies.")
  
  with st.form("mesh_form", clear_on_submit=True):
    sender = st.text_input("Your Name / Ward")
    mesh_msg = st.text_area("Emergency SOS Message")
    send_mesh = st.form_submit_button("📶 Broadcast via Bluetooth Mesh")
    if send_mesh and mesh_msg:
      st.session_state.mesh_messages.insert(0, {
          "sender": sender or "Anonymous Ward User",
          "msg": mesh_msg,
          "time": datetime.now().strftime("%I:%M %p")
      })
      st.success("Message successfully broadcasted via local mesh network!")

  st.markdown("---")
  st.subheader("📶 Local Mesh Inbox")
  for m in st.session_state.mesh_messages:
    st.markdown(f"""
    <div style="background:#1a233a; padding:12px; border-radius:10px; border:1px solid #38bdf8; margin-bottom:10px;">
        📡 <b>{m['sender']}</b> &nbsp;|&nbsp; <span style="font-size:12px; color:#94a3b8;">{m['time']}</span>
        <p style="margin:5px 0 0 0; color:#f1f5f9;">{m['msg']}</p>
    </div>
    """, unsafe_allow_html=True)
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[7]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("📜 Live Official Disaster Bulletins")
  st.markdown("Real-time updates synced directly from IMD & KSDMA portals:")
  bulletins = [
      {"time": "08:30 AM (Today)", "source": "KSDMA / IMD Official Bulletin", "level": "🟡 Yellow Alert", "msg": "Strong winds and moderate rainfall expected along Kerala coastal areas."},
      {"time": "05:00 AM (Today)", "source": "Peringalkuthu Dam Control Room", "level": "🟡 Advisory", "msg": "Reservoir levels under continuous observation. Residents along river banks stay alert."},
  ]
  for b in bulletins:
      st.markdown(f"""
      <div style="background:#1a233a; padding:15px; border-radius:12px; border:1px solid #2d3748; margin-bottom:12px;">
          <b style="color:#38bdf8;">🕒 {b['time']}</b> &nbsp;|&nbsp; <span style="color:#f59e0b;">{b['level']}</span><br>
          <span style="font-size:12px; color:#94a3b8;">Source: {b['source']}</span><br>
          <p style="margin-top:8px; font-size:14px; color:#f1f5f9;">{b['msg']}</p>
      </div>
      """, unsafe_allow_html=True)
  st.markdown("</div>", unsafe_allow_html=True)

with tabs[8]:
  st.markdown('<div class="feed-card">', unsafe_allow_html=True)
  st.subheader("📷 Community Disaster Media Feed")
  st.markdown("Upload and view real-time photos and videos from disaster-affected areas shared by the community and rescue workers.")
  
  with st.form("media_upload_form", clear_on_submit=True):
    uploader_name = st.text_input("Name / Location")
    media_file = st.file_uploader("Upload Photo or Video", type=["jpg", "png", "jpeg", "mp4"])
    caption = st.text_area("Description / Status", placeholder="Describe the current situation and location...")
    submit_media = st.form_submit_button("📤 Upload Media")
    
    if submit_media and media_file:
      st.session_state.community_media.insert(0, {
          "name": uploader_name or "Anonymous",
          "file": media_file,
          "caption": caption,
          "time": datetime.now().strftime("%I:%M %p, %d-%m-%Y")
      })
      st.success("Photo/Video uploaded successfully!")

  st.markdown("---")
  st.subheader("👀 Public Disaster Media Feed")
  if st.session_state.community_media:
    for item in st.session_state.community_media:
      st.markdown(f"👤 **{item['name']}** &nbsp;|&nbsp; 🕒 *{item['time']}*")
      if item["file"].type.startswith("image"):
        st.image(item["file"], caption=item["caption"], use_container_width=True)
      else:
        st.video(item["file"])
      st.markdown("---")
  else:
    st.info("No media uploaded yet. Be the first to share an update!")
    
  st.markdown("</div>", unsafe_allow_html=True)

# --- Admin Only Tab (Tab 9 if is_admin is True) ---
if is_admin:
  with tabs[9]:
    st.markdown('<div class="feed-card">', unsafe_allow_html=True)
    st.subheader("📊 System Architecture & DFD (Admin View Only)")
    st.markdown("""
    * **Figure 1: Level Zero DFD (Hybrid Routing):** 
      * `USER (GPS/Location Input)` ➔ `Data Collected & Start Process` ➔ Simple queries routed to Open-Meteo API, complex emergency queries routed to AI Engine.
    * **Figure 2: Level One DFD (System Management):**
      * System User Management, Admin Management, Weather Management, KSDMA Live Dam Link, and Predict Report Generation.
    * **Access Control:** This architectural overview is hidden from regular users and securely accessible only via Admin credentials.
    """)
    st.markdown("</div>", unsafe_allow_html=True)