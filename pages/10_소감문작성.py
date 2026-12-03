import streamlit as st
from google import genai
from google.genai import types

# 1. 페이지 기본 설정 (요즘 감성의 넓고 깔끔한 레이아웃)
st.set_page_config(
    page_title="소감문 메이커 | AI 글쓰기 스튜디오",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 2. 커스텀 CSS (미니멀 & 모던 노트 스타일, 알약형 태그 디자인)
st.markdown("""
<style>
    @import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');
    
    html, body, [class*="css"] {
        font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, sans-serif;
    }
    .main-header {
        background: linear-gradient(135deg, #F8FAFC 0%, #EEF2FF 100%);
        padding: 2rem 2.5rem;
        border-radius: 16px;
        border: 1px solid #E2E8F0;
        margin-bottom: 1.5rem;
    }
    .main-header h1 {
        color: #1E293B;
        font-size: 1.9rem;
        font-weight: 800;
        margin-bottom: 0.4rem;
        letter-spacing: -0.02em;
    }
    .main-header p {
        color: #64748B;
        font-size: 1rem;
        margin: 0;
    }
    .stat-box {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 0.8rem 1.2rem;
        text-align: center;
    }
    .stat-label {
        font-size: 0.8rem;
        color: #64748B;
        font-weight: 600;
    }
    .stat-value {
        font-size: 1.3rem;
        color: #4F46E5;
        font-weight: 800;
    }
    div[data-baseweb="tag"] {
        background-color: #EEF2FF !important;
        color: #4338CA !important;
        border-radius: 8px !important;
    }
</style>
""", unsafe_allow_html=True)

# 3. 헤더 영역
st.markdown("""
<div class="main-header">
    <h1>✍️ AI 소감문 작성 스튜디오</h1>
    <p>핵심 키워드만 고르면 차분하고 단정한 <b>'~한다'</b> 체의 완성도 높은 소감문을 작성해 줍니다.</p>
</div>
""", unsafe_allow_html=True)

# 4. 카테고리별 단어 데이터 (뜻 제외, 깔끔한 단어 리스트)
WORD_CATEGORIES = {
    "💡 깨달음과 배움": [
        "느끼다", "깨닫다", "배우다", "터득하다", "성찰하다", "발견하다", "와닿다", "되새기다"
    ],
    "🥰 감동과 긍정": [
        "벅차다", "뿌듯하다", "감동적이다", "인상 깊다", "흥미롭다", "유익하다", "소중하다", "보람차다"
    ],
    "🔄 변화와 다짐": [
        "다짐하다", "결심하다", "성장하다", "변화하다", "기대하다", "계기", "실천하다"
    ],
    "🌟 깊은 인상과 여운": [
        "여운", "울림", "기억", "소회", "안타깝다", "아쉽다", "감회"
    ]
}

# 세션 상태 초기화
if "generated_text" not in st.session_state:
    st.session_state.generated_text = ""

# 5. 메인 2단 레이아웃 (좌측: 설정 및 입력 / 우측: 결과 및 편집)
left_col, right_col = st.columns([1.1, 1], gap="large")

with left_col:
    with st.container(border=True):
        st.subheader("1️⃣ 기본 정보 설정")
        
        edu_name = st.text_input(
            "교육명 (필수)",
            placeholder="예: 2026 청소년 리더십 캠프, 진로 탐색 특강 등"
        )
        
        col_len, col_space = st.columns([1.2, 1])
        with col_len:
            target_length = st.number_input(
                "목표 글자 수",
                min_value=100,
                max_value=3000,
                value=500,
                step=50
            )
        with col_space:
            st.write("") # 줄맞춤용 여백
            exclude_spaces = st.toggle("공백 제외 기준", value=False, help="켜면 띄어쓰기를 제외한 순수 글자 수로 맞춥니다.")

    with st.container(border=True):
        st.subheader("2️⃣ 핵심 단어 선택 (5개 ~ 20개)")
        st.caption("소감문에 자연스럽게 녹여낼 표현을 카테고리별로 골라보세요.")
        
        selected_words = []
        for category, words in WORD_CATEGORIES.items():
            # Streamlit 최신 기능인 pills 사용 (클릭하기 편한 알약 UI)
            chosen = st.pills(
                label=category,
                options=words,
                selection_mode="multi",
                key=f"pills_{category}"
            )
            if chosen:
                selected_words.extend(chosen)
        
        word_count = len(selected_words)
        if word_count < 5:
            st.warning(f"현재 **{word_count}개** 선택됨 — 최소 **5개** 이상 선택해 주세요.")
        elif word_count > 20:
            st.error(f"현재 **{word_count}개** 선택됨 — 최대 **20개**까지만 선택할 수 있습니다.")
        else:
            st.success(f"현재 **{word_count}개** 선택됨 (작성 가능!)")

    with st.container(border=True):
        st.subheader("3️⃣ 나만의 생각 메모 (선택)")
        user_memo = st.text_area(
            "교육 중 기억에 남는 장면이나 느낀 점을 자유롭게 적어주세요.",
            placeholder="예: 조별 활동에서 친구들과 의견을 조율하던 과정이 가장 기억에 남음. 앞으로도 경청하는 태도를 가져야겠다고 생각함.",
            height=100
        )

    # 생성 버튼
    generate_btn = st.button(
        "✨ 소감문 생성하기",
        type="primary",
        use_container_width=True
    )

# 6. Gemini API 호출 로직
if generate_btn:
    if not edu_name.strip():
        st.toast("⚠️ 교육명을 입력해 주세요!", icon="🚨")
    elif not (5 <= len(selected_words) <= 20):
        st.toast("⚠️ 단어를 최소 5개에서 최대 20개 사이로 선택해 주세요!", icon="🚨")
    elif "gemini_api" not in st.secrets:
        st.error("스트림릿 Secrets에 `gemini_api` 키가 설정되어 있지 않습니다.")
    else:
        with right_col:
            with st.spinner("선택한 단어를 엮어 차분한 소감문을 작성하는 중입니다..."):
                try:
                    client = genai.Client(api_key=st.secrets["gemini_api"])
                    
                    space_rule = "공백(띄어쓰기)을 제외한 순수 글자 수" if exclude_spaces else "공백(띄어쓰기)을 포함한 전체 글자 수"
                    memo_text = user_memo.strip() if user_memo.strip() else "별도 메모 없음 (교육명과 선택한 단어의 맥락에 맞춰 자연스럽게 서술할 것)"
                    words_str = ", ".join(selected_words)

                    prompt = f"""
당신은 글을 매우 정갈하고 깊이 있게 쓰는 작가입니다. 아래 조건에 맞춰 교육 소감문을 작성해 주세요.

[작성 조건]
1. 교육명: {edu_name}
2. 필수 포함 단어 ({len(selected_words)}개): {words_str}
   - 위 단어들을 문맥에 맞게 자연스럽게 활용하세요. (활용형 변형 가능, 예: '느끼다' -> '느꼈다', '느낀다')
3. 사용자 간단 소감/메모: {memo_text}
4. 목표 분량: {space_rule} 기준으로 약 {target_length}자 내외 (목표 글자 수의 ±10% 이내로 정확하게 맞출 것)
5. 문체 및 어조 (매우 중요):
   - 반드시 모든 문장의 끝을 '~한다', '~했다', '~된다', '~이었다'와 같은 **평서형 해라체(문어체)**로 작성할 것. ('~합니다', '~해요' 절대 사용 금지)
   - 감정적으로 과장되거나 유치하지 않게, 차분하고 정중하며 예의 바르고 품격 있는 어조를 유지할 것.
6. 출력 형식:
   - 제목이나 부연 설명, 글자 수 안내 문구 없이 **오직 소감문 본문만** 출력할 것.
"""
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            temperature=0.7,
                        )
                    )
                    st.session_state.generated_text = response.text.strip()
                except Exception as e:
                    st.error(f"소감문 생성 중 오류가 발생했습니다: {e}")

# 7. 우측 결과 확인 및 편집/다운로드 영역
with right_col:
    with st.container(border=True):
        st.subheader("📄 완성된 소감문")
        
        if st.session_state.generated_text:
            st.caption("내용을 직접 수정할 수 있으며, 수정에 따라 아래 글자 수가 실시간으로 반영됩니다.")
            
            # 사용자가 직접 수정 가능한 에디터
            edited_text = st.text_area(
                label="소감문 편집창",
                value=st.session_state.generated_text,
                height=380,
                label_visibility="collapsed"
            )
            st.session_state.generated_text = edited_text

            # 실시간 글자 수 계산
            len_with_space = len(edited_text)
            len_without_space = len(edited_text.replace(" ", "").replace("\n", ""))

            stat_c1, stat_c2, stat_c3 = st.columns(3)
            with stat_c1:
                st.markdown(f"""
                <div class="stat-box">
                    <div class="stat-label">목표 글자 수</div>
                    <div class="stat-value">{target_length}자</div>
                </div>
                """, unsafe_allow_html=True)
            with stat_c2:
                st.markdown(f"""
                <div class="stat-box">
                    <div class="stat-label">공백 포함</div>
                    <div class="stat-value">{len_with_space}자</div>
                </div>
                """, unsafe_allow_html=True)
            with stat_c3:
                st.markdown(f"""
                <div class="stat-box">
                    <div class="stat-label">공백 제외</div>
                    <div class="stat-value">{len_without_space}자</div>
                </div>
                """, unsafe_allow_html=True)

            st.write("")
            
            # 편의 기능: 다운로드 & 복사용 코드블록
            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                file_title = f"{edu_name.strip()}_소감문.txt" if edu_name.strip() else "소감문.txt"
                st.download_button(
                    label="📥 텍스트 파일(.txt) 저장",
                    data=edited_text,
                    file_name=file_title,
                    mime="text/plain",
                    use_container_width=True
                )
            with btn_col2:
                with st.popover("📋 한 번에 복사하기", use_container_width=True):
                    st.caption("우측 상단 복사 아이콘을 누르면 클립보드에 복사됩니다.")
                    st.code(edited_text, language=None)
        else:
            st.info("👈 왼쪽에서 교육명과 단어를 선택한 뒤 **[✨ 소감문 생성하기]** 버튼을 눌러주세요.")
            st.markdown("""
            **💡 깔끔한 소감문 작성 팁**
            - **5~8개** 정도의 단어를 고르면 글의 흐름이 가장 자연스럽습니다.
            - **나만의 생각 메모**에 구체적인 활동 내용을 한 줄만 적어주어도 훨씬 생생한 소감문이 완성됩니다.
            - 생성 후 오른쪽 화면에서 문장을 자유롭게 다듬고 실시간 글자 수를 확인할 수 있습니다.
            """)
