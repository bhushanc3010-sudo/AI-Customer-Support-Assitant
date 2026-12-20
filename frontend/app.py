"""Streamlit SaaS frontend for Customers, Support Agents, and Administrators."""

import html
import streamlit as st

from api_client import APIClient
from components.charts import (
    agent_performance_chart,
    ai_vs_human_chart,
    bar_chart_from_dict,
    daily_trend_chart,
    pie_chart_from_dict,
)
from components.ui_helpers import (
    inject_custom_css,
    priority_pill,
    render_hero,
    render_kpi_card,
    status_pill,
)

st.set_page_config(
    page_title="AI Customer Support Assistant",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)


def init_session() -> None:
    st.session_state.setdefault("token", None)
    st.session_state.setdefault("user", None)
    st.session_state.setdefault("active_conversation_id", None)
    st.session_state.setdefault("last_ai_turn", None)


def render_auth_screen() -> None:
    render_hero(
        "AI-Powered Customer Support Assistant",
        "Instant RAG-grounded answers, automatic issue classification, and seamless human escalation.",
        badge="Gemini AI • RAG Knowledge Base • RBAC",
    )

    col_info, col_auth = st.columns([1.05, 1.2], gap="large")

    with col_info:
        st.subheader("Why this Support Platform?")
        st.markdown(
            """
            <div class="feature-card">
                <h4>⚡ Instant Knowledge-Grounded Answers</h4>
                <p>Searches uploaded company PDFs, TXT, and Markdown docs using vector similarity before answering.</p>
            </div>
            <div class="feature-card">
                <h4>🎯 Smart Triage & Issue Classification</h4>
                <p>Automatically detects category, priority, sentiment, and confidence score on every message.</p>
            </div>
            <div class="feature-card">
                <h4>🤝 Human-in-the-Loop Escalation</h4>
                <p>Creates support tickets only after your confirmation and routes them directly to agents.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_auth:
        tab_login, tab_register = st.tabs(["Sign In", "Customer Registration"])
        client = APIClient()

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email Address", placeholder="you@example.com")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submitted:
                ok, data = client.request("POST", "/auth/login", {"email": email, "password": password})
                if ok:
                    st.session_state.token = data["access_token"]
                    st.session_state.user = data["user"]
                    st.rerun()
                else:
                    st.error(data)

        with tab_register:
            with st.form("register_form"):
                full_name = st.text_input("Full Name", placeholder="Alex Morgan")
                reg_email = st.text_input("Email Address", placeholder="alex@example.com")
                reg_pass = st.text_input("Password (minimum 8 characters)", type="password")
                reg_sub = st.form_submit_button("Create Customer Account", type="primary", use_container_width=True)
            if reg_sub:
                ok, data = client.request(
                    "POST",
                    "/auth/register",
                    {"full_name": full_name, "email": reg_email, "password": reg_pass},
                )
                if ok:
                    st.session_state.token = data["access_token"]
                    st.session_state.user = data["user"]
                    st.success("Account created! Welcome aboard.")
                    st.rerun()
                else:
                    st.error(data)


def render_notifications_section(client: APIClient) -> None:
    st.subheader("Notifications")
    ok, notifs = client.request("GET", "/notifications")
    if not ok:
        st.error(notifs)
        return
    if not notifs:
        st.info("You're all caught up — no notifications.")
        return

    for n in notifs:
        badge = "🔵 Unread" if not n["is_read"] else "✅ Read"
        with st.container(border=True):
            c1, c2 = st.columns([5, 1.2])
            c1.markdown(f"**{n['title']}** &nbsp; `{badge}`")
            c1.caption(f"{n['message']} • {n['created_at'][:19].replace('T', ' ')} UTC")
            if not n["is_read"]:
                if c2.button("Mark Read", key=f"read_{n['notification_id']}"):
                    client.request("POST", f"/notifications/{n['notification_id']}/read")
                    st.rerun()


def render_customer_portal(client: APIClient, user: dict) -> None:
    page = st.sidebar.radio(
        "Navigation",
        [
            "AI Support Chat",
            "Conversation History",
            "My Tickets",
            "Notifications",
            "Submit Feedback",
            "Profile",
        ],
    )

    if page == "AI Support Chat":
        render_hero(
            "AI Support Assistant",
            "Ask questions in natural language. Sources from our knowledge base are cited automatically.",
            badge="Customer Support",
        )
        col_top1, col_top2 = st.columns([4, 1.2])
        with col_top2:
            if st.button("+ New Conversation", use_container_width=True):
                st.session_state.active_conversation_id = None
                st.session_state.last_ai_turn = None
                st.rerun()

        if st.session_state.active_conversation_id:
            ok, msgs = client.request(
                "GET", f"/chat/conversations/{st.session_state.active_conversation_id}/messages"
            )
            if ok:
                for m in msgs:
                    if m["message_type"] == "INTERNAL_NOTE":
                        continue
                    role = "user" if m["sender_type"] == "CUSTOMER" else "assistant"
                    with st.chat_message(role):
                        st.write(m["message_content"])

        prompt = st.chat_input("Describe your question or issue...")
        if prompt:
            with st.spinner("Searching knowledge base and generating AI response..."):
                ok, res = client.request(
                    "POST",
                    "/chat/message",
                    {
                        "conversation_id": st.session_state.active_conversation_id,
                        "message": prompt,
                    },
                )
            if ok:
                st.session_state.active_conversation_id = res["conversation"]["conversation_id"]
                st.session_state.last_ai_turn = res
                st.rerun()
            else:
                st.error(res)

        turn = st.session_state.last_ai_turn
        if turn:
            ai = turn["structured_ai"]
            st.divider()
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                render_kpi_card("Category", ai["issue_category"], "🏷️")
            with c2:
                render_kpi_card("Priority", ai["priority"], "🚦")
            with c3:
                render_kpi_card("Sentiment", ai["sentiment"], "💬")
            with c4:
                render_kpi_card("Confidence", f"{ai['confidence_score']:.0%}", "🎯")

            st.info(f"**Recommended Next Step:** {ai['recommended_next_step']}")

            if ai["knowledge_sources"]:
                with st.expander("Knowledge Sources Cited", expanded=True):
                    for src in ai["knowledge_sources"]:
                        st.markdown(
                            f"- **{src['document_name']}** (chunk `{src['chunk_index']}`, "
                            f"similarity `{src['similarity']:.2f}`)"
                        )

            c_left, c_right = st.columns(2)
            with c_left:
                if st.button("✅ Confirm Issue Resolved by AI", use_container_width=True):
                    ok, _ = client.request(
                        "POST",
                        f"/chat/conversations/{turn['conversation']['conversation_id']}/confirm-resolved",
                    )
                    if ok:
                        st.success("Marked as resolved. Thank you for confirming!")
            with c_right:
                with st.expander("🎫 Create Support Ticket (Requires Confirmation)", expanded=turn["requires_customer_confirmation"]):
                    title = st.text_input("Ticket Title", value=f"{ai['issue_category']} Support Request")
                    desc = st.text_area("Issue Details", value=turn["user_message"]["message_content"])
                    if st.button("Confirm & Create Support Ticket", type="primary", use_container_width=True):
                        ok, tkt = client.request(
                            "POST",
                            "/tickets",
                            {
                                "conversation_id": turn["conversation"]["conversation_id"],
                                "issue_title": title,
                                "issue_description": desc,
                                "category": ai["issue_category"],
                                "priority": ai["priority"],
                                "confirmed_by_customer": True,
                            },
                        )
                        if ok:
                            st.success(f"Support Ticket Created: **{tkt['ticket_number']}**")
                        else:
                            st.error(tkt)

    elif page == "Conversation History":
        render_hero("Conversation History", "Review past support sessions or resume an active chat.")
        ok, convs = client.request("GET", "/chat/conversations")
        if ok and convs:
            for c in convs:
                with st.container(border=True):
                    col1, col2 = st.columns([4, 1.2])
                    col1.markdown(
                        f"**{html.escape(c['conversation_title'])}** &nbsp; {status_pill(c['status'])}",
                        unsafe_allow_html=True,
                    )
                    col1.caption(f"Updated: {c['updated_at'][:19].replace('T', ' ')} UTC")
                    if col2.button("Open Chat", key=f"open_{c['conversation_id']}", use_container_width=True):
                        st.session_state.active_conversation_id = c["conversation_id"]
                        st.session_state.last_ai_turn = None
                        st.rerun()
        elif ok:
            st.info("No conversations yet. Start one from AI Support Chat!")
        else:
            st.error(convs)

    elif page == "My Tickets":
        render_hero("My Support Tickets", "Track ticket progress, agent replies, and resolution notes.")
        status_filter = st.selectbox("Filter by Status", ["All", "OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"])
        params = {} if status_filter == "All" else {"status": status_filter}
        ok, tickets = client.request("GET", "/tickets", params=params)
        if ok and tickets:
            for t in tickets:
                with st.container(border=True):
                    st.markdown(
                        f"**{t['ticket_number']}** — {html.escape(t['issue_title'])} &nbsp; "
                        f"{status_pill(t['status'])} &nbsp; {priority_pill(t['priority'])}",
                        unsafe_allow_html=True,
                    )
                    st.caption(f"Category: {t['category']} • Created: {t['created_at'][:19].replace('T', ' ')} UTC")
                    st.write(t["issue_description"])
                    if t["resolution_notes"]:
                        st.success(f"**Resolution Notes:** {t['resolution_notes']}")
                    if t["status"] in ("RESOLVED", "CLOSED"):
                        if st.button("Reopen Ticket", key=f"reopen_{t['ticket_id']}"):
                            ok2, _ = client.request(
                                "PATCH", f"/tickets/{t['ticket_id']}/status", {"status": "OPEN"}
                            )
                            if ok2:
                                st.success("Ticket reopened.")
                                st.rerun()
        elif ok:
            st.info("No support tickets found.")
        else:
            st.error(tickets)

    elif page == "Notifications":
        render_hero("Notifications", "Updates on your support tickets and escalations.")
        render_notifications_section(client)

    elif page == "Submit Feedback":
        render_hero("Customer Feedback", "Rate your support experience to help us improve.")
        ok, convs = client.request("GET", "/chat/conversations")
        if ok and convs:
            options = {f"{c['conversation_title']} ({c['status']})": c["conversation_id"] for c in convs}
            selected = st.selectbox("Select Conversation", list(options.keys()))
            rating = st.slider("Satisfaction Rating (1 = Poor, 5 = Excellent)", 1, 5, 5)
            comments = st.text_area("Additional Comments (optional)")
            if st.button("Submit Feedback", type="primary"):
                ok2, res = client.request(
                    "POST",
                    "/chat/feedback",
                    {"conversation_id": options[selected], "rating": rating, "comments": comments},
                )
                if ok2:
                    st.success("Thank you for your feedback!")
                else:
                    st.error(res)
        else:
            st.info("Start a conversation first before submitting feedback.")

    elif page == "Profile":
        render_hero("My Profile", "Your account details.")
        with st.container(border=True):
            st.write(f"**Full Name:** {user['full_name']}")
            st.write(f"**Email:** {user['email']}")
            st.write(f"**Role:** {user['role']}")
            st.write(f"**Member Since:** {user['created_at'][:10]}")


def render_agent_portal(client: APIClient) -> None:
    page = st.sidebar.radio("Agent Navigation", ["Assigned Tickets", "Notifications"])

    if page == "Notifications":
        render_hero("Agent Notifications", "New ticket assignments and escalations.")
        render_notifications_section(client)
        return

    render_hero("Support Agent Workspace", "Inspect assigned tickets, review conversation context, and resolve issues.", badge="Agent Portal")

    ok, tickets = client.request("GET", "/tickets")
    if not ok:
        st.error(tickets)
        return

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card("Assigned Tickets", len(tickets), "🎫")
    with c2:
        render_kpi_card("Active / Open", sum(1 for t in tickets if t["status"] in ("OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING")), "⏳")
    with c3:
        render_kpi_card("Resolved / Closed", sum(1 for t in tickets if t["status"] in ("RESOLVED", "CLOSED")), "✅")

    if not tickets:
        st.info("No tickets assigned to you yet.")
        return

    for t in tickets:
        with st.expander(f"{t['ticket_number']} | {t['issue_title']} [{t['status']} • {t['priority']}]"):
            st.markdown(
                f"{status_pill(t['status'])} &nbsp; {priority_pill(t['priority'])} &nbsp; **Category:** {t['category']}",
                unsafe_allow_html=True,
            )
            st.write(t["issue_description"])

            if t["conversation_id"]:
                ok_m, msgs = client.request("GET", f"/chat/conversations/{t['conversation_id']}/messages")
                if ok_m and msgs:
                    st.markdown("**Conversation Context:**")
                    for m in msgs:
                        tag = "📝 INTERNAL NOTE" if m["message_type"] == "INTERNAL_NOTE" else m["sender_type"]
                        st.caption(f"[{tag}] {m['message_content']}")

            col_reply, col_upd = st.columns(2, gap="medium")
            with col_reply:
                reply_text = st.text_area("Reply to Customer / Internal Note", key=f"reply_{t['ticket_id']}")
                is_note = st.checkbox("Save as Internal Note (hidden from customer)", key=f"note_{t['ticket_id']}")
                if st.button("Send Reply", key=f"send_{t['ticket_id']}", type="primary") and reply_text:
                    ok_r, res_r = client.request(
                        "POST",
                        f"/tickets/{t['ticket_id']}/reply",
                        {"message": reply_text, "is_internal_note": is_note},
                    )
                    if ok_r:
                        st.success("Reply saved.")
                        st.rerun()
                    else:
                        st.error(res_r)

            with col_upd:
                new_status = st.selectbox(
                    "Status",
                    ["OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"],
                    index=["OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"].index(t["status"]),
                    key=f"stat_{t['ticket_id']}",
                )
                new_priority = st.selectbox(
                    "Priority Override",
                    ["LOW", "MEDIUM", "HIGH", "CRITICAL"],
                    index=["LOW", "MEDIUM", "HIGH", "CRITICAL"].index(t["priority"]),
                    key=f"pri_{t['ticket_id']}",
                )
                notes = st.text_input("Resolution Notes", value=t["resolution_notes"] or "", key=f"res_{t['ticket_id']}")
                if st.button("Update Ticket", key=f"upd_{t['ticket_id']}"):
                    ok_u, res_u = client.request(
                        "PATCH",
                        f"/tickets/{t['ticket_id']}/status",
                        {"status": new_status, "priority": new_priority, "resolution_notes": notes or None},
                    )
                    if ok_u:
                        st.success("Ticket updated.")
                        st.rerun()
                    else:
                        st.error(res_u)


def render_admin_portal(client: APIClient) -> None:
    page = st.sidebar.radio(
        "Admin Navigation",
        [
            "Analytics Dashboard",
            "Ticket Management",
            "Knowledge Base (RAG)",
            "User Management",
            "Audit Logs",
            "Notifications",
        ],
    )

    if page == "Analytics Dashboard":
        render_hero("Executive Support Analytics", "Live KPIs, resolution metrics, and workload insights from your database.", badge="Admin Portal")
        ok, data = client.request("GET", "/analytics/summary")
        if not ok:
            st.error(data)
            return

        r1 = st.columns(4)
        with r1[0]:
            render_kpi_card("Total Customers", data["total_customers"], "👥")
        with r1[1]:
            render_kpi_card("Conversations", data["total_conversations"], "💬")
        with r1[2]:
            render_kpi_card("Open Tickets", data["open_tickets"], "🎫")
        with r1[3]:
            render_kpi_card("CSAT Score", f"{data['customer_satisfaction_score']:.2f} / 5", "⭐")

        r2 = st.columns(4)
        with r2[0]:
            render_kpi_card("Total Tickets", data["total_tickets"], "📋")
        with r2[1]:
            render_kpi_card("Resolved Tickets", data["resolved_tickets"], "✅")
        with r2[2]:
            render_kpi_card("Escalations", data["escalated_tickets"], "🚨")
        with r2[3]:
            render_kpi_card("Avg Resolution (hrs)", data["average_ticket_resolution_hours"], "⏱️")

        col_a, col_b = st.columns(2)
        with col_a:
            fig = daily_trend_chart(data["daily_conversations"])
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            fig_cat = bar_chart_from_dict(data["issues_by_category"], "Issues by Category", "Category")
            if fig_cat:
                st.plotly_chart(fig_cat, use_container_width=True)
            fig_stat = bar_chart_from_dict(data["tickets_by_status"], "Ticket Status Distribution", "Status")
            if fig_stat:
                st.plotly_chart(fig_stat, use_container_width=True)
        with col_b:
            st.plotly_chart(
                ai_vs_human_chart(data["ai_resolved_conversations"], data["human_resolved_conversations"]),
                use_container_width=True,
            )
            fig_pri = pie_chart_from_dict(data["tickets_by_priority"], "Tickets by Priority")
            if fig_pri:
                st.plotly_chart(fig_pri, use_container_width=True)
            fig_ag = agent_performance_chart(data["agent_performance"])
            if fig_ag:
                st.plotly_chart(fig_ag, use_container_width=True)

    elif page == "Ticket Management":
        render_hero("Ticket Management", "Search, filter, and assign support tickets to agents.")
        f1, f2, f3 = st.columns(3)
        search = f1.text_input("Search ticket # or title")
        status_f = f2.selectbox("Status", ["All", "OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"])
        priority_f = f3.selectbox("Priority", ["All", "LOW", "MEDIUM", "HIGH", "CRITICAL"])

        params = {}
        if search:
            params["search"] = search
        if status_f != "All":
            params["status"] = status_f
        if priority_f != "All":
            params["priority"] = priority_f

        ok_t, tickets = client.request("GET", "/tickets", params=params)
        ok_a, agents = client.request("GET", "/admin/users", params={"role": "AGENT"})
        agent_map = {f"{a['full_name']} ({a['email']})": a["user_id"] for a in agents} if ok_a else {}

        if ok_t and tickets:
            for t in tickets:
                with st.container(border=True):
                    st.markdown(
                        f"**{t['ticket_number']}** — {html.escape(t['issue_title'])} &nbsp; "
                        f"{status_pill(t['status'])} &nbsp; {priority_pill(t['priority'])}",
                        unsafe_allow_html=True,
                    )
                    st.write(t["issue_description"])
                    if agent_map:
                        c1, c2 = st.columns([3, 1])
                        chosen = c1.selectbox("Assign Agent", list(agent_map.keys()), key=f"ag_{t['ticket_id']}")
                        if c2.button("Assign", key=f"assign_{t['ticket_id']}", type="primary"):
                            ok_as, res_as = client.request(
                                "POST",
                                f"/tickets/{t['ticket_id']}/assign",
                                {"agent_id": agent_map[chosen]},
                            )
                            if ok_as:
                                st.success("Assigned!")
                                st.rerun()
                            else:
                                st.error(res_as)
        elif ok_t:
            st.info("No matching tickets found.")

    elif page == "Knowledge Base (RAG)":
        render_hero("Knowledge Base Management", "Upload PDF, TXT, or Markdown documentation for RAG retrieval.")
        uploaded = st.file_uploader("Upload Company Documentation", type=["pdf", "txt", "md"])
        if uploaded and st.button("Ingest & Embed Document", type="primary"):
            with st.spinner("Extracting text, chunking, and generating embeddings..."):
                ok, res = client.request(
                    "POST",
                    "/knowledge/upload",
                    files={"file": (uploaded.name, uploaded.getvalue())},
                )
            if ok:
                st.success(f"Ingested: **{res['document_name']}** ({res['document_status']})")
            else:
                st.error(res)

        ok_d, docs = client.request("GET", "/knowledge/documents")
        if ok_d and docs:
            st.subheader("Indexed Documents")
            for d in docs:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([4, 1.3, 1.3])
                    c1.markdown(f"**{html.escape(d['document_name'])}** (`{d['file_type']}` • `{d['document_status']}`)")
                    if c2.button("Reprocess", key=f"rep_{d['document_id']}", use_container_width=True):
                        client.request("POST", f"/knowledge/documents/{d['document_id']}/reprocess")
                        st.rerun()
                    if c3.button("Deactivate", key=f"deact_{d['document_id']}", use_container_width=True):
                        client.request("POST", f"/knowledge/documents/{d['document_id']}/deactivate")
                        st.rerun()

    elif page == "User Management":
        render_hero("User & Agent Management", "Create support agents, admins, or customer accounts.")
        with st.form("create_staff"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Full Name")
            email = c2.text_input("Email Address")
            c3, c4 = st.columns(2)
            pw = c3.text_input("Password", type="password")
            role = c4.selectbox("Role", ["AGENT", "ADMIN", "CUSTOMER"])
            if st.form_submit_button("Create Account", type="primary"):
                ok, res = client.request(
                    "POST",
                    "/admin/users",
                    {"full_name": name, "email": email, "password": pw, "role": role},
                )
                if ok:
                    st.success(f"Created {res['email']} ({res['role']})")
                else:
                    st.error(res)

        ok_u, users = client.request("GET", "/admin/users")
        if ok_u:
            st.dataframe(users, use_container_width=True)

    elif page == "Audit Logs":
        render_hero("Security & Audit Logs", "Trace authentication, ticket, and knowledge base actions.")
        ok_l, logs = client.request("GET", "/admin/audit-logs")
        if ok_l:
            st.dataframe(logs, use_container_width=True)

    elif page == "Notifications":
        render_hero("Admin Notifications", "System ticket and escalation alerts.")
        render_notifications_section(client)


def main() -> None:
    init_session()
    inject_custom_css()

    if not st.session_state.token:
        render_auth_screen()
        return

    user = st.session_state.user
    client = APIClient(token=st.session_state.token)

    st.sidebar.markdown(
        f"""
        <div class="sidebar-user">
            <div class="sidebar-user-name">👋 {html.escape(user['full_name'])}</div>
            <div class="sidebar-user-role">ROLE: {html.escape(user['role'])}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ok_n, notifs = client.request("GET", "/notifications")
    if ok_n:
        unread = sum(1 for n in notifs if not n["is_read"])
        if unread > 0:
            st.sidebar.warning(f"🔔 {unread} unread notification(s)")

    if st.sidebar.button("Logout", use_container_width=True):
        client.request("POST", "/auth/logout")
        st.session_state.token = None
        st.session_state.user = None
        st.session_state.active_conversation_id = None
        st.session_state.last_ai_turn = None
        st.rerun()

    if user["role"] == "CUSTOMER":
        render_customer_portal(client, user)
    elif user["role"] == "AGENT":
        render_agent_portal(client)
    else:
        render_admin_portal(client)


if __name__ == "__main__":
    main()
