# app.py
import streamlit as st
from claude_mcp import ask_with_retry


def handle_question(question):
    return ask_with_retry(question)


st.set_page_config(
    page_title="Knowledge Assistant",
    page_icon="📚",
    layout="centered",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 2.5rem; max-width: 760px; }
    [data-testid="stChatMessage"] { padding: 0.75rem 0; }
    h1 { font-size: 1.6rem; font-weight: 600; }
    [data-testid="stCaptionContainer"] { color: #5C6B7A; }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("### Knowledge Assistant")
    st.caption("Internal docs search")
    st.divider()
    st.markdown(
        "Ask a question and the assistant will search company "
        "knowledge in **Notion** to answer it."
    )
    st.divider()
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("Knowledge Assistant")
st.caption("Ask questions about our company docs. Powered by Claude + Notion MCP.")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    avatar = "🧑‍💼" if message["role"] == "user" else "📚"
    with st.chat_message(message["role"], avatar=avatar):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("What would you like to know?"):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑‍💼"):
        st.markdown(prompt)

    # Get assistant response
    with st.chat_message("assistant", avatar="📚"):
        with st.spinner("Searching knowledge base..."):
            answer = handle_question(prompt)
            st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
