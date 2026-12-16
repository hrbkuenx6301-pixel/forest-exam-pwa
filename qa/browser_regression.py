from pathlib import Path
from playwright.sync_api import sync_playwright
import json
import re

root=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={"width":824,"height":1318})
    errors=[]
    page.on("pageerror",lambda e:(errors.append(str(e)),print("JS ERROR:",str(e),flush=True)))
    page.goto("http://127.0.0.1:8765/index.html")
    # Simulate an existing production user on the same origin before upgrade.
    old_id=page.evaluate("all.find(q=>q.answer!=null).id")
    old_state={"answers":{old_id:2},"wrong":[old_id],"bookmarks":[old_id],"settings":{"autoGrade":True}}
    page.evaluate("(v)=>localStorage.setItem(KEY,JSON.stringify(v))",old_state)
    page.reload()
    assert page.evaluate("state") == old_state, "Existing study records not preserved"
    page.evaluate("save()")
    assert page.evaluate("JSON.parse(localStorage.getItem(KEY))") == old_state
    # Restore empty fixture for independent navigation/scoring regression.
    page.evaluate("localStorage.removeItem(KEY)")
    page.reload()
    page.locator('[data-page="study"]').click()
    try:
        page.locator("#csBody h2").wait_for(state="visible",timeout=5000)
    except Exception:
        print("PAGE ERRORS:", errors, flush=True)
        print("JS STATUS:",page.locator("#jsStatus").text_content(),flush=True)
        print("STUDY BODY:",page.locator("#csBody").inner_text(),flush=True)
        raise
    assert page.evaluate("conceptStudyData.length") == 95
    assert page.evaluate("all.length") == 800
    for spec in page.evaluate("Object.values(csCalcSpecs).flat().map(s=>({title:s.title,actual:s.run(s.fields.map(f=>f[1])),expected:s.expected}))"):
        assert abs(spec["actual"]-spec["expected"]) <= 1e-7*max(1,abs(spec["expected"])),spec
    page.select_option("#csSubject","조림학")
    page.select_option("#csChapter","8")
    assert page.locator("#csList button").count()==9
    page.locator("#csList button").filter(has_text="식재밀도와 계산").click()
    assert page.locator('[data-view="calc"]').count()==0
    page.locator('[data-page="formulas"]').click()
    assert page.locator("#formulaList .formula-card").count()==28
    page.select_option("#formulaSubject","조림학")
    assert page.locator("#formulaList .formula-card").count()==3
    page.locator("#formulaSearch").fill("정방형")
    assert page.locator("#formulaList .formula-card").count()==1
    page.evaluate("csOpen('aff-08-03')")
    page.locator('[data-view="recall"]').click()
    page.get_by_role("button",name="정답 보기",exact=True).click()
    page.get_by_role("button",name="모름 · 오늘 다시",exact=True).click()
    assert page.evaluate("Object.values(csRecallState).some(v=>v.grade==='again')")
    page.reload()
    assert page.evaluate("Object.values(csRecallState).some(v=>v.grade==='again')")
    page.locator('[data-page="study"]').click()
    page.evaluate("csOpen('aff-08-03')")
    page.locator('[data-view="practice"]').click()
    page.get_by_role("button",name=re.compile(r"전체 \d+문항 시작")).click()
    assert page.locator("#rvQuestion").is_visible()
    page.evaluate("rvIdx=rvSet.questions.findIndex(q=>q.answer!=null);checked=new Set();renderReview()")
    q=page.evaluate("rvSet.questions[rvIdx]")
    page.locator("#rvOptions .option").nth(q["answer"]%len(q["options"])).click()
    page.locator("#checkOne").click()
    assert page.evaluate("(id)=>state.wrong.includes(id)",q["id"])
    page.locator("#scoreSet").click()
    assert "자동채점" in page.locator("#setResult").inner_text()
    assert page.locator("#setResult .score-wrong").count()>=1
    page.locator("#setResult .score-wrong").first.click()
    assert page.evaluate("state.wrong.includes(rvSet.questions[rvIdx].id)")
    assert not errors,errors
    print("PASS: 28 calculator defaults, navigation, recall persistence, wrong answer and scoring")

    assert page.evaluate("""()=>{const days=dpRange(1,25);const topics=days.flatMap(d=>dpPlan(d).flatMap(t=>t.topics.map(x=>x.id)));return topics.length===95&&new Set(topics).size===95}""")
    assert page.evaluate("""()=>[26,51].every(start=>{const ids=dpRange(start,start===26?50:70).flatMap(d=>dpPlan(d).flatMap(t=>t.ids));return ids.length===781&&new Set(ids).size===781})""")
    assert page.evaluate("dpActive.length") == 86
    # Preserve legacy assignments and completion keys for first five days.
    assert page.evaluate("""()=>dpSubjects.every((_,j)=>dpBalancedTopics[j].slice(0,5).every((g,k)=>JSON.stringify(g.map(t=>t.id))===JSON.stringify(dpLegacyTopics[j][k].map(t=>t.id))))""")
    assert page.evaluate("""()=>{const ids=dpRange(1,25).flatMap(d=>dpPlan(d).flatMap(t=>t.ids));return ids.length===800&&new Set(ids).size===800}""")
    assert page.evaluate("""()=>{const old=dpState;try{dpState={start:'2026-12-13',done:{'2026-12-13:1:0':true,'2026-12-13:6:0':true,'2026-12-13:26:1':true},activity:{}};const legacy=JSON.stringify(dpState.done);if(!dpTaskDone(1,0,dpPlan(1)[0]))return false;if(dpTaskDone(26,1,dpPlan(26)[1]))return false;const completed=dpLegacyCompletedTopics();if(dpTaskDone(6,0,dpPlan(6)[0])!==dpPlan(6)[0].topics.every(t=>completed.has(t.id)))return false;return JSON.stringify(dpState.done)===legacy&&dpTaskKey(6,0)!=='2026-12-13:6:0'}finally{dpState=old}}""")

    page.evaluate("dpLog('calc');dpLog('recall','test');dpLog('recall','test')")
    assert page.evaluate("dpCounts().calc") == 1
    assert page.evaluate("dpCounts().recall") >= 1
    page.reload()
    assert page.evaluate("dpCounts().calc") == 1
    page.evaluate("dpState.start=dpDate();dpState.done={};dpSave();dpRender()")
    page.locator('[data-page="home"]').click()
    assert "계산" not in page.locator("#dailyPlan").inner_text()
    assert "인출" not in page.locator("#dailyPlan").inner_text()
    assert page.locator("#dailyPlan progress").get_attribute("max")=="2"
    page.locator("#dailyPlan input[type=checkbox]").first.check()
    page.locator("#dailyPlan input[type=checkbox]").nth(1).check()
    assert page.locator("#dailyPlan progress").get_attribute("value")=="2"
    assert not errors,errors

    # Missing calendar days never skip incomplete study assignments.
    assert page.evaluate("""()=>{const old=dpState;try{dpState={start:'2026-12-01',done:{},activity:{}};if(dpCurrentDay('2026-12-16')!==1)return false;dpState.done[dpTaskKey(1,0)]=true;if(dpCurrentDay('2026-12-20')!==1)return false;dpState.done[dpTaskKey(1,1)]=true;if(dpCurrentDay('2026-12-20')!==2)return false;dpState.completedOn='2026-12-20';dpState.completedDay=1;dpState.completedStart=dpState.start;return dpCurrentDay('2026-12-20')===1&&dpCurrentDay('2026-12-21')===2}finally{dpState=old}}""")
    assert "이월 학습" not in page.locator("#dailyPlan").inner_text()
    page.reload()
    assert page.locator("#dailyPlan progress").get_attribute("value")=="2"
    assert not errors,errors

    # Daily colors count only answers submitted for this assignment, not historic answers.
    page.evaluate("dpState.done={};dpState.answersByDay={};delete dpState.completedOn;delete dpState.completedDay;delete dpState.completedStart;dpSave();dpRender()")
    assert page.locator("#dailyPlan .dp-topic.dp-untouched").count()>0
    assert page.evaluate("""()=>{const t=dpPlan(1)[0].topics.find(t=>t.questionIds.length>1);dpMarkAnswered(t.questionIds[0]);dpMarkAnswered(t.questionIds[0]);return dpProgress(t.questionIds,1).count===1&&dpProgress(t.questionIds,1).status==='partial'}""")
    page.evaluate("dpRender()")
    assert page.locator("#dailyPlan .dp-topic.dp-partial").count()==1
    page.evaluate("dpPlan(1)[0].topics[0].questionIds.forEach(dpMarkAnswered);dpRender()")
    assert page.locator("#dailyPlan .dp-topic.dp-finished").count()>=1
    page.reload()
    assert page.locator("#dailyPlan .dp-topic.dp-finished").count()>=1
    assert not errors,errors
    browser.close()
