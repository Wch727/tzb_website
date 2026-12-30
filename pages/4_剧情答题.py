"""剧情答题页。"""

from __future__ import annotations

import html

import streamlit as st

from certificate import generate_certificate_svg
from activity_manager import get_activity
from dashboard_data import record_answer_event, record_participation_event, record_share_event
from game_components import (
    render_answer_arena,
    render_campaign_map,
    render_collectible_wall,
    render_collectible_unlock,
    render_command_center,
    render_combo_banner,
    render_debrief_panel,
    render_game_hud,
    render_hint_panel,
    render_quest_board,
    render_report_cards,
    render_reward_track,
    render_result_banner,
    render_tactic_preview,
)
from content_store import ROUTE_CHAPTERS
from leaderboard import build_user_share_text, record_leaderboard_entry
from media import render_audio_player, render_digital_human, render_node_image, render_svg_artwork
from quiz_engine import create_story_state, get_stage_package, submit_stage_answer
from role_system import get_role, list_roles
from streamlit_ui import (
    render_boss_stage_intro,
    render_boss_stage_outcome,
    render_detail_panels,
    render_formal_script,
    render_scroll_anchor,
    render_pending_scroll_to_top,
    render_section,
    render_top_nav,
    setup_page,
)
from template_renderer import render_template, render_template_block
from team_manager import build_team_member_summary, build_team_share_text, get_team, record_team_progress
from game import get_route_node


def _current_team() -> dict:
    """获取当前 session 绑定的小队。"""
    team_id = st.session_state.get("current_team_id", "")
    if not team_id:
        return {}
    team = get_team(team_id)
    if team:
        st.session_state["current_team_name"] = team.get("team_name", "")
        st.session_state["current_branch_name"] = team.get("branch_name", "")
    return team


def _ensure_story_state() -> dict:
    """确保剧情状态存在。"""
    story_state = st.session_state.get("story_state", {})
    if story_state:
        _record_story_entry(story_state)
        return story_state
    role_id = st.session_state.get("selected_role_id", "scout")
    activity_id = st.session_state.get("current_activity_id", "knowledge-contest")
    start_node_id = st.session_state.get("pending_game_start_node_id", "") or st.session_state.get("selected_node_id", "")
    story_state = create_story_state(role_id=role_id, activity_id=activity_id, start_node_id=start_node_id)
    st.session_state["story_state"] = story_state
    _record_story_entry(story_state)
    return story_state


def _record_story_entry(story_state: dict) -> None:
    """记录进入闯关活动。"""
    team = _current_team()
    enter_key = f"dashboard_participation::{story_state.get('activity_id', 'global')}::{st.session_state.get('user_name', '红色学习者')}"
    if not st.session_state.get(enter_key):
        record_participation_event(
            user_name=st.session_state.get("user_name", "红色学习者"),
            unit_name=st.session_state.get("unit_name", "体验组"),
            role_name=story_state.get("role_name", "侦察兵"),
            activity_id=story_state.get("activity_id", "global"),
            activity_name=story_state.get("activity_name", "长征主线闯关"),
            team_id=team.get("team_id", ""),
            team_name=team.get("team_name", ""),
            branch_name=team.get("branch_name", ""),
        )
        st.session_state[enter_key] = True


def _render_role_cards(roles: list[dict]) -> None:
    """渲染闯关身份卡。"""
    cards_html = "".join(
        render_template(
            "role_loadout_card.html",
            role_title=html.escape(item.get("title", "闯关身份")),
            role_name=html.escape(item.get("name", "侦察兵")),
            role_tagline=html.escape(item.get("tagline", "进入长征主线挑战。")),
            role_specialty=html.escape(item.get("specialty", "主线判断")),
            role_loadout=html.escape(item.get("loadout", "任务卡")),
            role_bonus=html.escape(item.get("bonus_text", "完成对应题型可获得额外奖励。")),
        )
        for item in roles
    )
    st.markdown(
        render_template_block(
            "role_loadout_grid.html",
            "game_components.css",
            cards_html=cards_html,
        ),
        unsafe_allow_html=True,
    )


def _render_game_lobby() -> None:
    """渲染闭卷闯关入口，把角色选择收进游戏页。"""
    roles = list_roles()
    current_activity = get_activity(st.session_state.get("current_activity_id", "knowledge-contest"))
    pending_node_id = st.session_state.get("pending_game_start_node_id", "") or st.session_state.get("selected_node_id", "")
    scope = current_activity.get("node_scope", [])
    chapters = []
    for number, chapter in enumerate(ROUTE_CHAPTERS, 1):
        ids = [key for key in chapter["node_ids"] if (not scope or key in scope) and get_route_node(key)]
        if ids:
            chapters.append((number, chapter, ids))
    if not chapters:
        st.info("本次活动没有开放关卡，请切换活动。")
        st.page_link("pages/6_活动中心.py", label="选择活动")
        return

    number, chapter, ids = next((c for c in chapters if pending_node_id in c[2]), chapters[0])
    if pending_node_id not in ids:
        pending_node_id = ids[0]
    target = get_route_node(pending_node_id)
    st.session_state["selected_game_chapter_id"] = chapter["id"]
    missions = [
        "封锁线正在收紧。带上有限的粮草，找出突围的路。",
        "前路未定。读懂会议背后的分歧，判断队伍该往哪里走。",
        "追兵逼近，江河阻路。你能抓住转瞬即逝的渡河时机吗？",
        "翻过雪山，穿越草地。最后一段路，怎样把队伍带到会师地？",
    ]
    with st.container(key="warRoom"):
        st.html(f'<div class="opsLabel">◆　剧情挑战　 /　{html.escape(current_activity.get("name", "长征主线"))}</div>')
        left, right = st.columns([.88, 1.32], vertical_alignment="center", gap="large")
        with left:
            st.html(f"""
                <div class="missionCopy">
                    <span>CHAPTER　0{number}　 /　{html.escape(chapter["title"])}</span>
                    <h1>{html.escape(target["title"])}</h1>
                    <p>{missions[number - 1]}</p>
                </div>""")
            with st.container(key="chooseStop", horizontal=True):
                for key in ids:
                    if st.button(get_route_node(key)["title"], key=f"level_{key}",
                                 type="primary" if key == pending_node_id else "secondary"):
                        _select_level(key)
            launch = st.empty()
            with st.popover("身份与署名", icon=":material/badge:"):
                identity_left, identity_right = st.columns(2)
                with identity_left:
                    st.session_state["user_name"] = st.text_input(
                        "参与者姓名",
                        value=st.session_state.get("user_name", "红色学习者"),
                    )
                with identity_right:
                    st.session_state["unit_name"] = st.text_input(
                        "班级 / 单位 / 小组",
                        value=st.session_state.get("unit_name", "体验组"),
                    )

                role_ids = [item["role_id"] for item in roles]
                selected_role_id = st.radio(
                    "选择本次闯关身份",
                    role_ids,
                    horizontal=True,
                    index=role_ids.index(st.session_state.get("selected_role_id", "scout"))
                    if st.session_state.get("selected_role_id", "scout") in role_ids
                    else 0,
                    format_func=lambda item: get_role(item).get("name", item),
                )
                selected_role = get_role(selected_role_id)
                st.session_state["selected_role_id"] = selected_role_id
                st.session_state["selected_role_name"] = selected_role.get("name", "侦察兵")

                with st.expander("各身份能力"):
                    _render_role_cards(roles)
            role = html.escape(selected_role["name"])
            st.html(f'<div class="supplies">{role}　 /　初始粮草 × {selected_role.get("starter_grain", 5)}　 /　闭卷答题</div>')
        with right:
            with st.container(key="chapterDeck"):
                slots = st.columns(len(chapters), gap="small")
                for slot, (num, item, stops) in zip(slots, chapters):
                    with slot, st.container(key=f"scene{num}"):
                        if st.button(f"{item['title']}  "+chr(10)+f"{len(stops)} 关",
                                     key=f"playChapter{num}", width="stretch",
                                     type="primary" if num == number else "secondary"):
                            _select_level(stops[0])
    if launch.button("开始行动", key="launchMission", icon=":material/play_arrow:", type="primary"):
        story_state = create_story_state(
            role_id=selected_role_id,
            activity_id=st.session_state.get("current_activity_id", "knowledge-contest"),
            start_node_id=pending_node_id,
        )
        st.session_state["story_state"] = story_state
        st.session_state["game_active"] = True
        st.session_state.pop("story_last_result", None)
        _record_story_entry(story_state)
        st.rerun()

    with st.expander("任务与奖励"):
        render_quest_board(st.session_state.get("story_state", {}).get("progress", {}), ROUTE_CHAPTERS)
        render_reward_track({"red_star_points": selected_role.get("starter_stars", 0),
                             "grain": selected_role.get("starter_grain", 5),
                             "rank_title": "红军新兵", "medals": [], "unlocked_cards": []})
        st.page_link("pages/3_长征路线.py", label="查看长征路线")


def _select_level(node_id: str) -> None:
    st.session_state["pending_game_start_node_id"] = node_id
    st.session_state["selected_node_id"] = node_id
    st.rerun()


def _build_boss_outcome_script(outcome: dict) -> str:
    """将大关复盘信息整理为可直接播报的讲解文本。"""
    if not outcome:
        return ""
    parts = [
        str(outcome.get("title", "") or "").strip(),
        str(outcome.get("lead", "") or "").strip(),
        str(outcome.get("focus", "") or "").strip(),
        str(outcome.get("closing", "") or "").strip(),
    ]
    return "\n\n".join(part for part in parts if part)


def _render_battle_briefing(stage: dict) -> None:
    """用任务面板替代 Markdown 列表，增强剧情关卡的游戏化质感。"""
    orders = [str(item).strip() for item in stage.get("squad_orders", []) if str(item).strip()]
    logs = [str(item).strip() for item in stage.get("battle_log", [])[:3] if str(item).strip()]
    node = stage.get("node", {}) or {}
    goals = [str(item).strip() for item in stage.get("mission_goals", [])[:3] if str(item).strip()]
    if not orders and not logs:
        return

    orders_html = "".join(
        render_template(
            "mission_ticket.html",
            label=f"命令 {index:02d}",
            text=html.escape(item),
        )
        for index, item in enumerate(orders, start=1)
    )
    logs_html = "".join(
        render_template(
            "war_log_line.html",
            label=f"记录 {index:02d}",
            text=html.escape(item),
        )
        for index, item in enumerate(logs, start=1)
    )
    objectives_html = "".join(
        render_template(
            "battle_objective.html",
            label=f"目标 {index:02d}",
            text=html.escape(item),
        )
        for index, item in enumerate(goals, start=1)
    )
    meta_items = [
        f"第 {stage.get('current_step', 1)} / {stage.get('total_steps', 1)} 关",
        stage.get("question_type", "情境选择题"),
        stage.get("stage_badge", "主线推进关"),
        stage.get("difficulty_label", "主线学习关"),
    ]
    meta_html = "".join(
        render_template("battle_meta_chip.html", text=html.escape(str(item)))
        for item in meta_items
        if str(item).strip()
    )
    fallback_order = render_template(
        "mission_ticket.html",
        label="命令",
        text="阅读当前材料，完成本关判断。",
    )
    fallback_objective = render_template(
        "battle_objective.html",
        label="目标",
        text="看清关卡情境，完成本关判断。",
    )
    fallback_log = render_template(
        "war_log_line.html",
        label="记录",
        text="本关将在作答后展开历史解析与延伸知识。",
    )
    st.markdown(
        render_template_block(
            "battle_briefing.html",
            "exhibit_components.css",
            node_title=html.escape(stage.get("node_title", stage.get("title", "当前关卡"))),
            campaign_title=html.escape(stage.get("campaign_title", "长征主线")),
            briefing_lead=html.escape(
                stage.get("mission_prompt")
                or node.get("summary")
                or "根据当前节点处境完成判断，提交后解锁解析与战后复盘。"
            ),
            meta_html=meta_html,
            orders_html=orders_html or fallback_order,
            objectives_html=objectives_html or fallback_objective,
            logs_html=logs_html or fallback_log,
        ),
        unsafe_allow_html=True,
    )


def _render_answer_result_at_top(last_result: dict, team: dict) -> None:
    """提交后优先展示上一关结果，避免用户误以为闯关没有响应。"""
    detail = last_result.get("answer_detail", {}) or {}
    answered_node = last_result.get("answered_node", {}) or {}
    answered_bundle = last_result.get("knowledge_cards", []) or []
    next_node = last_result.get("next_node", {}) or {}

    render_collectible_unlock(last_result.get("unlocked_card", {}))

    if last_result.get("boss_stage_outcome"):
        render_boss_stage_outcome(last_result.get("boss_stage_outcome", {}))

    render_debrief_panel(
        label="答案解析",
        title=f"{answered_node.get('title', '上一关')} · 正确答案",
        body=f"{detail.get('explanation', '当前题目暂无解析。')}\n\n正确答案：{detail.get('expected_answer', '当前题目未配置标准答案。')}",
    )

    render_debrief_panel(
        label="作战结果",
        title="本关复盘",
        body=last_result.get("battle_outcome", "本关作答已完成。"),
    )
    render_report_cards(last_result.get("after_action_report", []) or [], label_prefix="复盘")

    if last_result.get("tactic_match"):
        st.success("本关行动策略与节点环境匹配，已获得额外战术奖励。")

    review_manual = last_result.get("review_manual", []) or []
    if review_manual:
        render_section("战后复盘手册", "回看本关处境、判断依据与下一步推进方向。")
        render_detail_panels(review_manual)

    if last_result.get("continuation_story"):
        render_section("行军续报", "上一关完成后，主线继续向下一站推进。")
        render_formal_script(
            last_result.get("continuation_story", ""),
            title=f"{answered_node.get('title', '上一关')} · 行军续报",
            label="关后讲述",
            meta=["主线推进", answered_node.get("route_stage", "长征节点")],
        )

    chapter_completion = last_result.get("chapter_completion", {}) or {}
    if chapter_completion:
        render_section("阶段总结", "完成一个长征篇章后，先回望这一段征程，再进入下一阶段。")
        render_detail_panels(
            [
                {
                    "title": "完成篇章",
                    "desc": f"{chapter_completion.get('badge', '篇章结算')} · {chapter_completion.get('title', '主线篇章')}",
                },
                {
                    "title": "阶段奖励",
                    "desc": chapter_completion.get("reward_text", "阶段奖励已发放。"),
                },
                {
                    "title": "下一阶段",
                    "desc": chapter_completion.get("next_subtitle", "继续沿主线推进。"),
                },
            ]
        )
        render_formal_script(
            chapter_completion.get("script", ""),
            title=f"{chapter_completion.get('title', '长征篇章')}阶段讲述",
            label="阶段讲述稿",
            meta=[chapter_completion.get("badge", "篇章结算"), "阶段总结"],
        )

    if detail.get("extended_note"):
        st.markdown("### 延伸知识点")
        st.write(detail.get("extended_note", ""))

    if team:
        st.markdown("### 小队协作反馈")
        st.write(
            f"本次作答已经同步计入 **{team.get('team_name', st.session_state.get('current_team_name', '红军小队'))}**。"
            "小队战绩可在活动中心、排行榜和数据大屏中同步呈现。"
        )

    if answered_bundle:
        st.markdown("### 历史小课堂")
        for item in answered_bundle[:3]:
            st.markdown(f"- **{item.get('title', '')}**：{item.get('summary', item.get('answer', ''))}")

    figures = answered_node.get("figures", []) or []
    if figures:
        st.markdown("### 相关人物专题")
        figure_cols = st.columns(min(4, len(figures)))
        for index, figure_name in enumerate(figures):
            with figure_cols[index % len(figure_cols)]:
                if st.button(
                    f"查看{figure_name}专题",
                    key=f"top_result_figure::{answered_node.get('id', '')}::{figure_name}",
                    width="stretch",
                ):
                    st.session_state["selected_figure_name"] = figure_name
                    st.session_state["_scroll_to_top_once"] = True
                    st.switch_page("pages/13_人物专题.py")

    if next_node:
        st.markdown("### 下一关")
        st.write(f"{next_node.get('title', '')} | {next_node.get('summary', '')}")


setup_page("互动闯关", icon="🎮")
render_scroll_anchor()
render_top_nav("剧情答题")
if not st.session_state.get("game_active") or not st.session_state.get("story_state"):
    _render_game_lobby()
    render_pending_scroll_to_top()
    st.stop()

story_state = _ensure_story_state()
team = _current_team()
last_result = st.session_state.get("story_last_result")

if story_state.get("finished"):
    progress = story_state.get("progress", {})
    svg = generate_certificate_svg(
        user_name=st.session_state.get("user_name", "红色学习者"),
        unit_name=st.session_state.get("unit_name", "体验组"),
        activity_name=story_state.get("activity_name", "长征主线闯关"),
        rank_title=progress.get("rank_title", "红军新兵"),
        score=int(progress.get("red_star_points", 0)),
        medals=progress.get("medals", []),
    )
    st.session_state["story_state"]["progress"]["last_certificate_svg"] = svg

    render_section("结算页", "展示总积分、军衔、勋章、错题复盘、电子证书以及本次对小队/支部的贡献。")
    st.caption(
        f"参与身份：{st.session_state.get('user_name', '红色学习者')} | "
        f"{st.session_state.get('unit_name', '体验组')} | {story_state.get('role_name', '侦察兵')}"
    )
    render_game_hud(progress, team, story_state)

    if team:
        team_box, member_box = st.columns([1, 1.05])
        with team_box:
            st.markdown("### 小队协作结果")
            st.write(
                f"当前小队：**{team.get('team_name', '')}** | "
                f"{team.get('branch_name', '')} | 总分 {team.get('total_score', 0)}"
            )
            st.write(
                f"累计作答 {team.get('answered_count', 0)} 次，"
                f"正确 {team.get('correct_count', 0)} 次，粮草 {team.get('total_grain', 0)}。"
            )
        with member_box:
            st.markdown("### 个人在小队中的贡献")
            member_rows = build_team_member_summary(team.get("team_id", ""))
            current_user = st.session_state.get("user_name", "红色学习者")
            current_member = next((item for item in member_rows if item.get("user_name") == current_user), {})
            if current_member:
                st.write(
                    f"累计贡献分：{current_member.get('contribution_score', 0)}，"
                    f"粮草：{current_member.get('contribution_grain', 0)}，"
                    f"作答：{current_member.get('answered_count', 0)} 次。"
                )

    if progress.get("medals"):
        st.markdown("### 已获得勋章")
        st.write("、".join(progress.get("medals", [])))
    if progress.get("unlocked_cards"):
        render_section("长征纪念卡图鉴", "每答对一关都会解锁对应节点纪念卡，形成自己的长征记忆册。")
        render_collectible_wall(progress.get("unlocked_cards", []))
    if progress.get("wrong_book"):
        st.markdown("### 错题复盘")
        for item in progress.get("wrong_book", []):
            with st.expander(item.get("title", "错题"), expanded=False):
                st.write(f"题目：{item.get('question', '')}")
                st.write(f"所选答案：{item.get('selected_answer', '')}")
                st.write(f"正确答案：{item.get('expected_answer', '')}")
                st.write(f"解析：{item.get('explanation', '')}")
                if st.button(
                    f"重挑战：{item.get('title', '错题关卡')}",
                    key=f"retry_wrong::{item.get('node_id', '')}",
                    width="stretch",
                ):
                    st.session_state["pending_game_start_node_id"] = item.get("node_id", "")
                    st.session_state["selected_node_id"] = item.get("node_id", "")
                    st.session_state["story_state"] = {}
                    st.session_state["game_active"] = False
                    st.session_state["_scroll_to_top_once"] = True
                    st.rerun()

    record_key = f"leaderboard_recorded::{story_state.get('activity_id', 'global')}"
    if not st.session_state.get(record_key):
        record_leaderboard_entry(
            {
                "user_name": st.session_state.get("user_name", "红色学习者"),
                "unit_name": st.session_state.get("unit_name", "体验组"),
                "role_name": story_state.get("role_name", "侦察兵"),
                "activity_id": story_state.get("activity_id", "global"),
                "activity_name": story_state.get("activity_name", "长征主线闯关"),
                "team_id": team.get("team_id", ""),
                "team_name": team.get("team_name", ""),
                "branch_name": team.get("branch_name", st.session_state.get("unit_name", "体验组")),
                "score": progress.get("red_star_points", 0),
                "grain": progress.get("grain", 0),
                "rank_title": progress.get("rank_title", "红军新兵"),
                "medals": progress.get("medals", []),
                "completed_nodes": len(progress.get("completed_nodes", [])),
                "answered_count": progress.get("answered_count", 0),
            }
        )
        st.session_state[record_key] = True

    st.markdown("### 电子证书")
    render_svg_artwork(svg, "电子结业证书")
    st.download_button(
        "下载电子证书（SVG）",
        data=svg.encode("utf-8"),
        file_name="long_march_certificate.svg",
        mime="image/svg+xml",
        width="stretch",
    )

    personal_share = build_user_share_text(
        st.session_state.get("user_name", "红色学习者"),
        story_state.get("activity_id", "global"),
    )
    team_share = build_team_share_text(team.get("team_id", ""), st.session_state.get("user_name", ""))
    share_left, share_right = st.columns(2)
    with share_left:
        st.text_area("个人战绩分享文案", value=personal_share, height=130)
        if st.button("广播个人战绩", width="stretch", disabled=not personal_share):
            record_share_event(
                user_name=st.session_state.get("user_name", "红色学习者"),
                unit_name=st.session_state.get("unit_name", "体验组"),
                activity_id=story_state.get("activity_id", "global"),
                activity_name=story_state.get("activity_name", "长征主线闯关"),
                share_text=personal_share,
                team_id=team.get("team_id", ""),
                team_name=team.get("team_name", ""),
                branch_name=team.get("branch_name", st.session_state.get("unit_name", "体验组")),
            )
            st.success("个人战绩已写入实时播报流。")
    with share_right:
        st.text_area("小队战绩分享文案", value=team_share, height=130)
        if st.button("广播小队战绩", width="stretch", disabled=not team_share):
            record_share_event(
                user_name=st.session_state.get("user_name", "红色学习者"),
                unit_name=st.session_state.get("unit_name", "体验组"),
                activity_id=story_state.get("activity_id", "global"),
                activity_name=story_state.get("activity_name", "长征主线闯关"),
                share_text=team_share,
                team_id=team.get("team_id", ""),
                team_name=team.get("team_name", ""),
                branch_name=team.get("branch_name", st.session_state.get("unit_name", "体验组")),
            )
            st.success("小队战绩已写入实时播报流。")

    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("查看排行榜", width="stretch"):
            st.switch_page("pages/7_排行榜.py")
    with col2:
        if st.button("前往活动中心", width="stretch"):
            st.switch_page("pages/6_活动中心.py")
    with col3:
        if st.button("重新开始活动", width="stretch"):
            st.session_state.pop(record_key, None)
            st.session_state.pop("story_last_result", None)
            st.session_state["story_state"] = {}
            st.session_state["game_active"] = False
            st.session_state["_scroll_to_top_once"] = True
            st.rerun()
    st.stop()

if last_result and last_result.get("answer_detail"):
    render_result_banner(last_result, team)
    title = last_result.get("next_node", {}).get("title", "下一关")
    st.write(last_result["answer_detail"].get("explanation", ""))
    if st.button(f"继续行动　→　{title}", type="primary"):
        st.session_state.pop("story_last_result", None)
        st.rerun()
    with st.expander("查看复盘与收集奖励"):
        _render_answer_result_at_top(last_result, team)
    render_pending_scroll_to_top()
    st.stop()

stage = get_stage_package(story_state)
node = stage.get("node", {})
progress = stage.get("progress", {})

route_nodes = [get_route_node(node_id) for node_id in story_state.get("node_ids", [])]
route_nodes = [item for item in route_nodes if item]
with st.container(key="battle"):
    chapter_num = next((i for i, c in enumerate(ROUTE_CHAPTERS, 1) if node["id"] in c["node_ids"]), 1)
    st.html(f"""<div class="battleHead">
        <span>行动　{story_state['current_index'] + 1:02d} / {len(route_nodes):02d}</span>
        <b>★ {progress.get('red_star_points', 0)}　　粮草 × {progress.get('grain', 0)}</b></div>""")
    scene, panel = st.columns([.85, 1.45], gap="large")
    with scene:
        st.html(f"""<div class="battleArt art{chapter_num}">
            <small>{html.escape(node.get('date', ''))}　/　{html.escape(story_state['role_name'])}</small>
            <h2>{html.escape(node['title'])}</h2></div>""")
        with st.expander("选择行动策略"):
            tactic_options = stage.get("tactic_options", []) or []
            selected_tactic_id = ""
            if tactic_options:
                tactic_map = {item.get("id", ""): item for item in tactic_options}
                selected_tactic_id = st.radio(
                    "请选择本关行动策略",
                    options=[item.get("id", "") for item in tactic_options],
                    format_func=lambda option: tactic_map.get(option, {}).get("title", option),
                    index=0,
                    key=f"tactic::{node.get('id', '')}",
                    horizontal=True,
                )
                render_tactic_preview(tactic_options, selected_tactic_id)

        with st.expander("查看战况与任务"):
            render_campaign_map(
                route_nodes,
                int(story_state.get("current_index", 0)),
                progress.get("completed_nodes", []),
            )
            render_command_center(stage, node, story_state, team)
            if stage.get("boss_stage"):
                render_boss_stage_intro(stage.get("boss_stage", {}))
                boss_media_left, boss_media_right = st.columns([1, 1])
                with boss_media_left:
                    boss_audio_path = render_audio_player(
                        text=stage.get("story_script", ""),
                        cache_key=f"boss-prologue::{node.get('id', '')}",
                        button_label="播放大关过场",
                    )
                with boss_media_right:
                    boss_digital_key = f"boss_digital::{node.get('id', '')}"
                    if st.button("切换大关讲解员模式", key=f"btn::{boss_digital_key}", width="stretch"):
                        st.session_state[boss_digital_key] = not st.session_state.get(
                            boss_digital_key,
                            False,
                        )
                if st.session_state.get(boss_digital_key, False):
                    render_digital_human(
                        section_text=stage.get("story_script", ""),
                        avatar_path=node.get("avatar", "assets/avatar/guide_digital_host.png"),
                        audio_path=boss_audio_path,
                        title=f"{node.get('title', '关键大关')}战役过场",
                        subtitle=stage.get("campaign_title", "关键大关"),
                        cache_key=f"boss-prologue::{node.get('id', '')}",
                    )

            render_game_hud(progress, team, story_state)
            render_combo_banner(progress)
            render_reward_track(progress, title="当前成长进度：积分、粮草、军衔、勋章与纪念卡")

            top_left, top_right = st.columns([1.05, 1.35])
            with top_left:
                render_node_image(node, caption=node.get("place", ""))
                if stage.get("question_type") == "地图纠错":
                    render_node_image(
                        {"title": "长征路线图", "image": "assets/images/changzheng_route_map.jpg", "place": "长征路线总览"},
                        caption="地图纠错题辅助路线图",
                    )
                if stage.get("question_type") == "听音辨曲" and stage.get("audio_text"):
                    render_audio_player(
                        text=stage.get("audio_text", ""),
                        cache_key=f"quiz-audio-{node.get('id', '')}",
                        button_label="播放音频线索",
                    )
                st.caption(f"时间：{node.get('date', '未标注')}")
                st.caption(f"地点：{node.get('place', '未标注')}")

            with top_right:
                st.markdown(f"## {node.get('title', '')}")
                if stage.get("prologue"):
                    st.markdown(f"**过场导语：** {stage.get('prologue', '')}")
                st.markdown(f"**题型：** {stage.get('question_type', '情境选择题')}")
                st.markdown(f"**角色任务提示：** {stage.get('role_brief', '')}")
                st.info("本关为闭卷挑战。请依据此前在展览页完成的学习和当前材料作出判断；答案提交后将解锁解析、知识卡片与下一站导览。")
                role_task = stage.get("role_task", {}) or {}
                if role_task:
                    st.markdown("### 本关角色任务卡")
                    st.write(role_task.get("mission_brief", ""))
                    for item in role_task.get("checklist", []):
                        st.markdown(f"- {item}")
                    if role_task.get("reward_hint"):
                        st.caption(f"奖励提示：{role_task.get('reward_hint', '')}")
                if team:
                    st.markdown("### 小队协作状态")
                    st.write(
                        f"本次作答将为 **{team.get('team_name', '')}** 累积战绩，"
                        f"小队总分 {team.get('total_score', 0)}，"
                        f"队员 {len(team.get('members', []))} 人。"
                    )

            render_section("作战简报", "本区只保留本关任务与作答规则，详细历史讲解将在提交答案后展开。")
            render_detail_panels(
                [
                    {
                        "title": "本关目标",
                        "desc": "；".join(stage.get("mission_goals", [])[:2]) or "先看背景，再判断行动与历史意义。",
                    },
                    {
                        "title": "风险提示",
                        "desc": stage.get("risk_hint", "节点背景越清晰，历史判断越容易落到关键处。"),
                    },
                    {
                        "title": "奖励预告",
                        "desc": stage.get("reward_hint", "答对即可获得积分与粮草；策略契合还能获得额外奖励。"),
                    },
                ]
            )

            _render_battle_briefing(stage)

    with panel:
        st.html(f'<div class="opsLabel">{html.escape(stage.get("question_type","情境选择"))}</div>')
        st.subheader(stage.get("question", ""))
        if stage.get("question_type") in {"看图识史", "地图纠错"}:
            picture = node if stage["question_type"] == "看图识史" else {"image":"assets/images/changzheng_route_map.jpg","title":"路线图"}
            render_node_image(picture, caption=picture.get("title", ""))
        if stage.get("question_type") == "听音辨曲" and stage.get("audio_text"):
            render_audio_player(text=stage["audio_text"], cache_key=f"clue-{node['id']}", button_label="播放音频线索")
        with st.expander("查看题目材料"):
            render_answer_arena(stage, node)
        with st.container(key="answers"):
            answer = st.radio("作答选项", stage.get("options", []), index=None,
                              key=f"story_answer_{node['id']}", label_visibility="collapsed")
        submit = st.button("确认答案", width="stretch", type="primary", disabled=not answer)
        hint_key = f"game_hint_unlocked::{node.get('id', '')}"
        hint_cols = st.columns([1.1, 2])
        with hint_cols[0]:
            hint_disabled = bool(st.session_state.get(hint_key)) or int(progress.get("grain", 0) or 0) <= 0
            if st.button(
                "消耗 1 粮草查看线索" if not st.session_state.get(hint_key) else "线索已解锁",
                key=f"unlock_hint::{node.get('id', '')}",
                width="stretch",
                disabled=hint_disabled,
            ):
                story_state["progress"]["grain"] = max(0, int(progress.get("grain", 0) or 0) - 1)
                st.session_state["story_state"] = story_state
                st.session_state[hint_key] = True
                st.rerun()
        with hint_cols[1]:
            st.caption("线索只提示判断方向，不直接给答案；粮草不足时无法查看。")
        if st.session_state.get(hint_key):
            render_hint_panel(stage, stage.get("role", {}) or {})


if submit:
    old_progress = story_state.get("progress", {}) or {}
    result = submit_stage_answer(story_state, answer or "", tactic_id=selected_tactic_id)
    answer_detail = result.get("answer_detail", {})
    answered_node = result.get("answered_node", {}) or {}
    new_progress = result.get("progress", {}) or {}
    score_delta = int(new_progress.get("red_star_points", 0)) - int(old_progress.get("red_star_points", 0))
    grain_delta = int(new_progress.get("grain", 0)) - int(old_progress.get("grain", 0))

    if team:
        updated_team = record_team_progress(
            team_id=team.get("team_id", ""),
            user_name=st.session_state.get("user_name", "红色学习者"),
            unit_name=st.session_state.get("unit_name", "体验组"),
            role_name=story_state.get("role_name", "侦察兵"),
            node_id=answered_node.get("id", ""),
            node_title=answered_node.get("title", ""),
            score_delta=score_delta,
            grain_delta=grain_delta,
            correct=result.get("correct", False),
        )
        if updated_team:
            st.session_state["current_team_name"] = updated_team.get("team_name", "")
            st.session_state["current_branch_name"] = updated_team.get("branch_name", "")
            team = updated_team

    share_text = build_team_share_text(team.get("team_id", ""), st.session_state.get("user_name", "")) if team else ""
    record_answer_event(
        user_name=st.session_state.get("user_name", "红色学习者"),
        unit_name=st.session_state.get("unit_name", "体验组"),
        role_name=story_state.get("role_name", "侦察兵"),
        activity_id=story_state.get("activity_id", "global"),
        activity_name=story_state.get("activity_name", "长征主线闯关"),
        node_id=answered_node.get("id", ""),
        node_title=answered_node.get("title", ""),
        question_type=answer_detail.get("question_type", stage.get("question_type", "情境选择题")),
        correct=result.get("correct", False),
        mode_label="剧情答题",
        team_id=team.get("team_id", "") if team else "",
        team_name=team.get("team_name", "") if team else "",
        branch_name=team.get("branch_name", st.session_state.get("unit_name", "体验组")) if team else "",
        share_text=share_text,
    )
    result["reward_delta"] = {
        "score_delta": score_delta,
        "grain_delta": grain_delta,
    }
    st.session_state["story_state"] = result.get("state", story_state)
    st.session_state["story_last_result"] = result
    st.session_state["_scroll_to_top_once"] = True
    st.rerun()

render_pending_scroll_to_top()
