"""长征路线页。"""

from __future__ import annotations

import streamlit as st

from activity_manager import get_activity
from content_store import get_route_chapters
from media import render_node_image
from streamlit_ui import render_section, render_top_nav, setup_page


setup_page("长征路线", icon="🗺️")
render_top_nav("长征路线")

activity = get_activity(st.session_state.get("current_activity_id", ""))
allowed_node_ids = set(activity.get("node_scope", []) if activity else [])
chapters = get_route_chapters()

chapter_ids = [item.get("id", "") for item in chapters]
query_chapter_id = st.query_params.get("chapter_id", "")
if isinstance(query_chapter_id, list):
    query_chapter_id = query_chapter_id[0] if query_chapter_id else ""
selected_chapter_id = query_chapter_id or st.session_state.get("selected_chapter_id", chapter_ids[0] if chapter_ids else "")
if selected_chapter_id not in chapter_ids and chapter_ids:
    selected_chapter_id = chapter_ids[0]
st.session_state["selected_chapter_id"] = selected_chapter_id

selected_chapter = next((item for item in chapters if item.get("id") == st.session_state.get("selected_chapter_id")), chapters[0] if chapters else {})

render_section("长征路线")
with st.container(key="routeTabs"):
    chapter_nav_cols = st.columns(max(1, len(chapters)))
    for index, chapter in enumerate(chapters):
        with chapter_nav_cols[index]:
            active = chapter.get("id") == selected_chapter_id
            if st.button(
                f"{index + 1:02d}　{chapter.get('title', '')}",
                key=f"chapter_nav_{chapter.get('id')}",
                type="primary" if active else "secondary", width="stretch",
            ):
                st.session_state["selected_chapter_id"] = chapter["id"]
                st.query_params["chapter_id"] = chapter["id"]
                st.rerun()

st.write(selected_chapter.get("subtitle", ""))
nodes = selected_chapter.get("nodes", [])
with st.container(key="waypoints", horizontal=True):
    for index, node in enumerate(nodes):
        if st.button(node["title"], key=f"stop_{node['id']}", icon=":material/location_on:"):
            st.session_state["selected_node_id"] = node["id"]
            st.switch_page("pages/14_节点展项.py")

node_cols = st.columns(2)
for index, node in enumerate(selected_chapter.get("nodes", [])):
    with node_cols[index % 2]:
        render_node_image(node, caption=node.get("place", ""))
        st.markdown(f"#### {node.get('title', '')}")
        st.caption(f"{node.get('date', '')} · {node.get('place', '')}")
        st.write(node.get("summary", ""))
        st.caption(f"{node.get('significance', '')[:110]}...")
        if node.get("id") in allowed_node_ids:
            st.caption("互动节点：由此进入本段征程的闯关学习。")
        action_left, action_right = st.columns(2)
        with action_left:
            if st.button("进入展项", key=f"chapter_node_{node.get('id')}", width="stretch", type="primary"):
                st.session_state["selected_chapter_id"] = selected_chapter.get("id", "")
                st.session_state["selected_node_id"] = node.get("id", "")
                st.switch_page("pages/14_节点展项.py")
        with action_right:
            if st.button("进入闭卷闯关", key=f"chapter_quiz_{node.get('id')}", width="stretch"):
                st.session_state["selected_node_id"] = node.get("id", "")
                st.session_state["pending_game_start_node_id"] = node.get("id", "")
                st.session_state["story_state"] = {}
                st.session_state["game_active"] = False
                st.session_state["_scroll_to_top_once"] = True
                st.switch_page("pages/4_剧情答题.py")
