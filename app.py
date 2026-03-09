# app.py
import streamlit as st
from claude_mcp import ask_with_retry


def handle_question(question):
    return ask_with_retry(question)


st.set_page_config(page_title="Knowledge Assistant", page_icon="📚")
st.title("Knowledge Assistant")
st.caption("Ask questions about our company docs. Powered by Claude + Notion MCP.")

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("What would you like to know?"):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Get assistant response
    with st.chat_message("assistant"):
        with st.spinner("Searching knowledge base..."):
            answer = handle_question(prompt)
            st.markdown(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer})
