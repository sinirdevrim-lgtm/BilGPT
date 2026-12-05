import streamlit as st
import google.generativeai as genai
import json
import os
import re

st.set_page_config(page_title="BilGPT", page_icon="🤖", layout="wide")

CONFIG_FILE = "ai_config.json"

DEFAULT_CONFIG = {
    "bot_name": "BilGPT",
    "welcome_message": "Merhaba! Bugün sana nasıl yardımcı olabilirim?",
    "ai_enabled": True,
    "model_name": "gemini-2.5-flash",
    "system_instruction": "Sen yardımcı, net ve anlaşılır bir yapay zekâ asistanısın.",
    "banned_words": [],
    "ban_mode": "block",  # "block" (engelle) veya "mask" (*** ile sansürle)
    "quick_prompts": [
        "Bugün bana ne önerebilirsin?",
        "Kısa bir özet çıkar",
        "Bana ilginç bir bilgi ver"
    ]
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                cfg = DEFAULT_CONFIG.copy()
                cfg.update(loaded)
                return cfg
        except Exception:
            return DEFAULT_CONFIG.copy()
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

if "ai_config" not in st.session_state:
    st.session_state.ai_config = load_config()

if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

cfg = st.session_state.ai_config

def find_banned(text):
    return [w.strip() for w in cfg["banned_words"] if w.strip() and w.strip().lower() in text.lower()]

def censor_text(text):
    out = text
    for w in cfg["banned_words"]:
        clean_w = w.strip()
        if clean_w:
            out = re.sub(re.escape(clean_w), "***", out, flags=re.IGNORECASE)
    return out

api_key = st.secrets.get("GEMINI_API_KEY", "")
if api_key:
    genai.configure(api_key=api_key)

# --- YAN MENÜ ---
with st.sidebar:
    st.header("🧭 Menü")
    if st.session_state.is_admin:
        page = st.radio("Sayfa", ["💬 Sohbet", "🛠️ Admin Paneli"])
        st.success("Admin girişi aktif")
        if st.button("Çıkış Yap", use_container_width=True):
            st.session_state.is_admin = False
            st.rerun()
    else:
        page = "💬 Sohbet"
        st.divider()
        with st.expander("🔐 Admin Girişi"):
            u_in = st.text_input("Kullanıcı Adı")
            p_in = st.text_input("Şifre", type="password")
            if st.button("Giriş Yap", use_container_width=True):
                real_u = st.secrets.get("ADMIN_USERNAME", "admin")
                real_p = st.secrets.get("ADMIN_PASSWORD", "12345")
                if u_in == real_u and p_in == real_p:
                    st.session_state.is_admin = True
                    st.rerun()
                else:
                    st.error("Kullanıcı adı veya şifre yanlış.")

# ==========================================
# 1. SOHBET EKRANI (HERKESE AÇIK)
# ==========================================
if page == "💬 Sohbet":
    st.title(cfg["bot_name"])
    st.caption(cfg["welcome_message"])

    if not cfg["ai_enabled"]:
        st.warning("Yapay zekâ şu anda yönetici tarafından kapatıldı.")
    elif not api_key:
        st.error("Secrets bölümüne `GEMINI_API_KEY` eklenmemiş.")
    else:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # --- HIZLI METİN BUTONLARI ---
        quick_list = [q.strip() for q in cfg.get("quick_prompts", []) if q.strip()]
        if quick_list:
            st.caption("⚡ Hızlı Metinler:")
            cols = st.columns(min(len(quick_list), 3))
            for idx, q_text in enumerate(quick_list):
                if cols[idx % 3].button(q_text, key=f"qp_{idx}", use_container_width=True):
                    st.session_state.pending_prompt = q_text
                    st.rerun()

        typed_prompt = st.chat_input("Bir şey yaz...")
        prompt = typed_prompt or st.session_state.pending_prompt
        if st.session_state.pending_prompt:
            st.session_state.pending_prompt = None

        if prompt:
            banned_hits = find_banned(prompt)
            if banned_hits and cfg["ban_mode"] == "block":
                st.error("Mesajın yasaklı kelime içerdiği için gönderilmedi.")
            else:
                final_prompt = censor_text(prompt) if (banned_hits and cfg["ban_mode"] == "mask") else prompt
                st.session_state.messages.append({"role": "user", "content": final_prompt})
                with st.chat_message("user"):
                    st.markdown(final_prompt)

                with st.chat_message("assistant"):
                    with st.spinner("Düşünüyor..."):
                        try:
                            model = genai.GenerativeModel(
                                model_name=cfg["model_name"],
                                system_instruction=cfg["system_instruction"]
                            )
                            history_for_api = [
                                {
                                    "role": "user" if m["role"] == "user" else "model",
                                    "parts": [m["content"]]
                                }
                                for m in st.session_state.messages[:-1]
                            ]
                            chat = model.start_chat(history=history_for_api)
                            response = chat.send_message(final_prompt)
                            reply = censor_text(response.text)
                            st.markdown(reply)
                            st.session_state.messages.append({"role": "assistant", "content": reply})
                        except Exception as e:
                            st.error(f"Hata oluştu: {e}")

# ==========================================
# 2. ADMİN PANELİ (SADECE SENİN HESABIN)
# ==========================================
elif page == "🛠️ Admin Paneli" and st.session_state.is_admin:
    st.title("🛠️ Admin Paneli")

    tab1, tab2, tab3, tab4 = st.tabs([
        "⚡ Hızlı Metinler",
        "🚫 Yasaklı Kelimeler",
        "⚙️ Yapay Zekâ Ayarları",
        "💾 Sohbet & Yedek"
    ])

    # --- TAB 1: HIZLI METİNLER ---
    with tab1:
        st.subheader("Hızlı Metin Butonlarını Yönet")
        st.caption("Ziyaretçilerin sohbet ekranında tek tıkla gönderebileceği hazır mesajları buradan ayarlayabilirsin.")

        new_qp = st.text_input("Yeni hızlı metin ekle", placeholder="Örn: Bugünün en önemli gelişmesi nedir?")
        if st.button("Hızlı Metin Ekle"):
            if new_qp.strip() and new_qp.strip() not in cfg["quick_prompts"]:
                cfg["quick_prompts"].append(new_qp.strip())
                save_config(cfg)
                st.success("Hızlı metin eklendi!")
                st.rerun()

        bulk_qp = st.text_area(
            "Tüm hızlı metinler (her satıra bir tane yazın - silmek için satırı silin):",
            value="\n".join(cfg.get("quick_prompts", [])),
            height=180
        )
        if st.button("Hızlı Metinleri Kaydet"):
            cfg["quick_prompts"] = [line.strip() for line in bulk_qp.splitlines() if line.strip()]
            save_config(cfg)
            st.success("Hızlı metinler güncellendi!")
            st.rerun()

    # --- TAB 2: YASAKLI KELİMELER ---
    with tab2:
        st.subheader("Yasaklı Kelime Yönetimi")
        mode = st.radio(
            "Yasaklı kelime yakalandığında işlem:",
            options=["block", "mask"],
            format_func=lambda x: "Mesajı engelle" if x == "block" else "Kelimeyi *** yap",
            index=0 if cfg["ban_mode"] == "block" else 1
        )
        if mode != cfg["ban_mode"]:
            cfg["ban_mode"] = mode
            save_config(cfg)
            st.success("Filtre modu kaydedildi.")

        add_w = st.text_input("Yeni yasaklı kelime ekle")
        if st.button("Ekle"):
            if add_w.strip() and add_w.strip().lower() not in [x.lower() for x in cfg["banned_words"]]:
                cfg["banned_words"].append(add_w.strip())
                save_config(cfg)
                st.success(f"'{add_w.strip()}' eklendi.")
                st.rerun()

        bulk_words = st.text_area(
            "Tüm yasaklı kelimeler (her satıra bir tane):",
            value="\n".join(cfg["banned_words"]),
            height=180
        )
        if st.button("Listeyi Kaydet"):
            cfg["banned_words"] = [line.strip() for line in bulk_words.splitlines() if line.strip()]
            save_config(cfg)
            st.success("Yasaklı kelime listesi güncellendi.")
            st.rerun()

    # --- TAB 3: YAPAY ZEKÂ AYARLARI ---
    with tab3:
        st.subheader("Yapay Zekâ Davranış ve Model Ayarları")
        b_name = st.text_input("Bot Adı", value=cfg["bot_name"])
        w_msg = st.text_input("Karşılama Mesajı", value=cfg["welcome_message"])
        enabled = st.toggle("Yapay Zekâ Aktif Olsun", value=cfg["ai_enabled"])
        m_choice = st.selectbox(
            "Model Seçimi",
            ["gemini-2.5-flash", "gemini-2.5-pro"],
            index=0 if cfg["model_name"] == "gemini-2.5-flash" else 1
        )
        sys_inst = st.text_area("Sistem Talimatı (Kurallar / Kişilik)", value=cfg["system_instruction"], height=150)

        if st.button("Ayarları Kaydet"):
            cfg["bot_name"] = b_name.strip() or "BilGPT"
            cfg["welcome_message"] = w_msg.strip()
            cfg["ai_enabled"] = enabled
            cfg["model_name"] = m_choice
            cfg["system_instruction"] = sys_inst.strip()
            save_config(cfg)
            st.success("Yapay zekâ ayarları kaydedildi.")
            st.rerun()

    # --- TAB 4: YEDEKLEME ---
    with tab4:
        st.subheader("Sohbet Geçmişi ve Yedekleme")
        if st.button("🧹 Sohbet Geçmişini Temizle"):
            st.session_state.messages = []
            st.success("Sohbet geçmişi temizlendi.")
            st.rerun()

        st.download_button(
            label="📥 Ayarları JSON İndir",
            data=json.dumps(cfg, ensure_ascii=False, indent=2),
            file_name="ai_config.json",
            mime="application/json"
        )

        if st.button("⚠️ Ayarları Varsayılana Döndür"):
            st.session_state.ai_config = DEFAULT_CONFIG.copy()
            save_config(st.session_state.ai_config)
            st.warning("Varsayılan ayarlara dönüldü.")
            st.rerun()
