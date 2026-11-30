import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
import pytz
from urllib.parse import unquote

# 페이지 기본 설정
st.set_page_config(page_title="기상청 3일 날씨 예보", page_icon="🌤️", layout="wide")

# 주요 시·도별 기상청 격자 좌표 (nx, ny)
CITY_COORDS = {
    "서울특별시": (60, 127),
    "부산광역시": (98, 76),
    "대구광역시": (89, 90),
    "인천광역시": (55, 124),
    "광주광역시": (58, 74),
    "대전광역시": (67, 100),
    "울산광역시": (102, 84),
    "세종특별자치시": (66, 103),
    "경기도 (수원)": (60, 121),
    "강원도 (춘천)": (73, 134),
    "충청북도 (청주)": (69, 107),
    "충청남도 (홍성)": (55, 106),
    "전북특별자치도 (전주)": (63, 89),
    "전라남도 (무안)": (50, 67),
    "경상북도 (안동)": (91, 106),
    "경상남도 (창원)": (90, 77),
    "제주특별자치도": (52, 38)
}

# 하늘상태 및 강수형태 아이콘 변환 함수
def get_weather_status(sky, pty):
    # 강수형태(PTY) 우선 확인: 0(없음), 1(비), 2(비/눈), 3(눈), 4(소나기)
    pty_map = {
        "1": "🌧️ 비",
        "2": "🌨️ 비/눈",
        "3": "❄️ 눈",
        "4": "🌦️ 소나기"
    }
    if pty in pty_map:
        return pty_map[pty]
    
    # 하늘상태(SKY): 1(맑음), 3(구름많음), 4(흐림)
    sky_map = {
        "1": "☀️ 맑음",
        "3": "⛅ 구름많음",
        "4": "☁️ 흐림"
    }
    return sky_map.get(sky, "🌤️ 정보없음")

# 기상청 단기예보 API 호출 함수
@st.cache_data(ttl=1800)  # 30분 캐싱
def fetch_kma_forecast(nx, ny):
    kst = pytz.timezone('Asia/Seoul')
    now = datetime.now(kst)
    
    # 오늘 아침~모레 저녁까지 3일치 데이터를 온전히 받기 위해 어제 2300 발표 기준 사용
    yesterday = now - timedelta(days=1)
    base_date = yesterday.strftime("%Y%m%d")
    base_time = "2300"

    # 시크릿 키 로드 및 디코딩 처리 (Encoding/Decoding 키 모두 호환)
    raw_key = st.secrets["kma_api"]
    service_key = unquote(raw_key)

    url = "http://apis.data.go.kr/1360000/VilageFcstInfoService_2.0/getVilageFcst"
    params = {
        "serviceKey": service_key,
        "pageNo": "1",
        "numOfRows": "1000",
        "dataType": "JSON",
        "base_date": base_date,
        "base_time": base_time,
        "nx": nx,
        "ny": ny
    }

    response = requests.get(url, params=params, timeout=10)
    data = response.json()

    header = data.get("response", {}).get("header", {})
    if header.get("resultCode") != "00":
        raise ValueError(f"API 오류 ({header.get('resultCode')}): {header.get('resultMsg')}")

    items = data["response"]["body"]["items"]["item"]
    return pd.DataFrame(items), now

# 데이터 가공 함수
def parse_forecast(df, now):
    # 필요한 카테고리만 필터링: TMP(1시간 기온), SKY(하늘상태), PTY(강수형태), REH(습도)
    target_cats = ["TMP", "SKY", "PTY", "REH"]
    df_filtered = df[df["category"].isin(target_cats)].copy()
    
    # 피벗 테이블로 날짜/시간별 정리
    pivoted = df_filtered.pivot_table(
        index=["fcstDate", "fcstTime"],
        columns="category",
        values="fcstValue",
        aggfunc="first"
    ).reset_index()

    # 현재 시각과 가장 가까운 오늘 기온 찾기
    today_str = now.strftime("%Y%m%d")
    current_hour_str = now.strftime("%H00")
    
    today_df = pivoted[pivoted["fcstDate"] == today_str]
    current_row = today_df[today_df["fcstTime"] >= current_hour_str]
    
    if not current_row.empty:
        current_temp = current_row.iloc[0]["TMP"]
        current_sky = current_row.iloc[0].get("SKY", "1")
        current_pty = current_row.iloc[0].get("PTY", "0")
        current_reh = current_row.iloc[0].get("REH", "-")
    else:
        current_temp = today_df.iloc[-1]["TMP"] if not today_df.empty else "-"
        current_sky = today_df.iloc[-1].get("SKY", "1") if not today_df.empty else "1"
        current_pty = today_df.iloc[-1].get("PTY", "0") if not today_df.empty else "0"
        current_reh = today_df.iloc[-1].get("REH", "-") if not today_df.empty else "-"

    current_info = {
        "temp": current_temp,
        "status": get_weather_status(current_sky, current_pty),
        "reh": current_reh
    }

    # 3일치 (오늘, 내일, 모레) 아침(06~09), 점심(12~15), 저녁(18~21) 대표 시각 매핑
    # 대표 시각: 아침 0900, 점심 1500, 저녁 2100 (또는 0600, 1200, 1800 기준 평균/대표값)
    time_slots = {
        "🌅 아침 (06~09시)": ["0600", "0700", "0800", "0900"],
        "☀️ 점심 (12~15시)": ["1200", "1300", "1400", "1500"],
        "🌙 저녁 (18~21시)": ["1800", "1900", "2000", "2100"]
    }

    days_forecast = []
    for i in range(3):
        target_date = now + timedelta(days=i)
        date_str = target_date.strftime("%Y%m%d")
        day_label = ["오늘", "내일", "모레"][i]
        formatted_date = f"{target_date.strftime('%m월 %d일')} ({day_label})"
        
        day_data = pivoted[pivoted["fcstDate"] == date_str]
        slots_result = {}

        for slot_name, hours in time_slots.items():
            slot_df = day_data[day_data["fcstTime"].isin(hours)]
            if not slot_df.empty:
                # 해당 시간대 평균 기온 및 평균 습도, 대표 하늘상태 추출
                avg_temp = round(slot_df["TMP"].astype(float).mean(), 1)
                avg_reh = int(round(slot_df["REH"].astype(float).mean()))
                mid_row = slot_df.iloc[len(slot_df) // 2]
                status = get_weather_status(mid_row.get("SKY", "1"), mid_row.get("PTY", "0"))
                slots_result[slot_name] = {
                    "temp": f"{avg_temp}°C",
                    "status": status,
                    "reh": f"{avg_reh}%"
                }
            else:
                slots_result[slot_name] = None

        days_forecast.append({
            "date": formatted_date,
            "slots": slots_result
        })

    return current_info, days_forecast

# --- UI 구성 ---
st.title("🌤️ 기상청 단기예보 웹앱")

# 사이드바 또는 상단 지역 선택
selected_city = st.selectbox("📍 지역을 선택하세요", list(CITY_COORDS.keys()))
nx, ny = CITY_COORDS[selected_city]

try:
    df_raw, now_kst = fetch_kma_forecast(nx, ny)
    current_info, three_days = parse_forecast(df_raw, now_kst)

    # 1. 오늘 날짜 & 현재 기온 크게 표시
    st.markdown("---")
    today_title = now_kst.strftime("%Y년 %m월 %d일 (%A)")
    st.subheader(f"📅 {today_title} | {selected_city}")

    col_main1, col_main2, col_main3 = st.columns([2, 1.5, 1.5])
    with col_main1:
        st.markdown(
            f"""
            <div style="background-color: #f0f4f8; padding: 24px; border-radius: 15px; text-align: center;">
                <p style="font-size: 18px; color: #555; margin-bottom: 5px;">현재 예상 기온</p>
                <p style="font-size: 56px; font-weight: bold; color: #1f77b4; margin: 0;">{current_info['temp']}°C</p>
            </div>
            """,
            unsafe_allow_html=True
        )
    with col_main2:
        st.markdown(
            f"""
            <div style="background-color: #f8f9fa; padding: 24px; border-radius: 15px; text-align: center;">
                <p style="font-size: 18px; color: #555; margin-bottom: 5px;">하늘 상태</p>
                <p style="font-size: 36px; font-weight: bold; color: #333; margin-top: 12px;">{current_info['status']}</p>
            </div>
            """,
            unsafe_allow_html=True
        )
    with col_main3:
        st.markdown(
            f"""
            <div style="background-color: #f8f9fa; padding: 24px; border-radius: 15px; text-align: center;">
                <p style="font-size: 18px; color: #555; margin-bottom: 5px;">현재 습도</p>
                <p style="font-size: 36px; font-weight: bold; color: #2ca02c; margin-top: 12px;">💧 {current_info['reh']}%</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    # 2. 3일간 예보 (아침, 점심, 저녁)
    st.markdown("---")
    st.subheader("🗓️ 3일간 시간대별 예보 (아침 · 점심 · 저녁)")

    day_cols = st.columns(3)
    for idx, day in enumerate(three_days):
        with day_cols[idx]:
            st.markdown(f"### {day['date']}")
            for slot_name, info in day["slots"].items():
                if info:
                    st.markdown(
                        f"""
                        <div style="border: 1px solid #e0e0e0; border-radius: 10px; padding: 14px; margin-bottom: 10px; background-color: #ffffff;">
                            <div style="font-weight: bold; font-size: 16px; margin-bottom: 6px;">{slot_name}</div>
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <span style="font-size: 22px; font-weight: bold; color: #d9534f;">{info['temp']}</span>
                                <span style="font-size: 16px;">{info['status']}</span>
                                <span style="font-size: 15px; color: #0275d8;">💧 {info['reh']}</span>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                else:
                    st.info(f"{slot_name}: 데이터 없음")

except KeyError:
    st.error("Streamlit Secrets에 `kma_api` 키가 설정되어 있지 않습니다. Settings > Secrets를 확인해주세요.")
except Exception as e:
    st.error(f"날씨 데이터를 불러오는 중 오류가 발생했습니다: {e}")
    st.caption("공공데이터포털 API 키 활성화 여부(발급 후 최대 1~2시간 소요) 또는 트래픽 초과 여부를 확인해주세요.")
