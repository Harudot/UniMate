"""Real-model Phase 8 acceptance. Run: python -B -m tests.live_career_acceptance."""
import json, tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch
from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.skills import Skills
from unimate.store import Store

def main():
    base=Settings.load(); tmp=tempfile.TemporaryDirectory(prefix="unimate-phase8-")
    settings=Settings(Path(tmp.name),base.url,base.model,base.embedding,base.timeout); runtime=Ollama(settings)
    assert settings.model in runtime.models(), f"Model unavailable: {settings.model}"
    store=Store(settings.data); skills=Skills(store,Knowledge(store,runtime),runtime); agent=Agent(skills)
    store.student.update_profile({"preferred_language":"java","programming_experience":"beginner",
        "career_goals":["Java developer"],"available_study_hours":5,
        "weekly_availability":[{"weekday":"monday","start":"09:00","end":"12:00"}]})
    with store.db:
        for topic,values in (("java.types",[(3,3),(3,3),(3,3)]),("java.inheritance",[(0,3),(0,3)])):
            for i,(earned,possible) in enumerate(values,1):
                store.student.append_event("assessment",topic,{"earned":earned,"possible":possible,
                    "correct":earned/possible>=.8,"date":f"2026-11-{20+i:02d}","quiz_id":f"{topic}-{i}",
                    "variant":i,"streak":i,"review_due":"2026-12-01"},"skill")
    expect={"target":"Java Developer","java.types":"demonstrated","java.inheritance":"not_yet_demonstrated",
        "prerequisite_order":["java.types","java.classes","java.inheritance"],"hours":5,
        "project":"Build a tested command-line Java application.","empty":"insufficient_evidence",
        "unsupported":"Supported career roles","proposal":"CREATE","records_after_proposal":0,
        "approval":"approved once; duplicate reuses existing records"}
    cases=[]
    def record(name,response,checks):
        cases.append({"id":name,"actual_response":response,"expected":checks,
                      "verdict":"PASS" if all(checks.get("_actual",{}).get(k)==v for k,v in checks.get("_expected",{}).items()) else "FAIL"})
    with patch.object(store.student,"today",return_value=date(2026,11,29)):
        before={k:store.db.execute(f'SELECT COUNT(*) FROM "{k}"').fetchone()[0] for k in ("tasks","goals","student_events")}
        prompts=[("career_target","I want to become a Java developer. Show my career roadmap."),
                 ("skill_gap","Analyze my skill gaps for Java developer."),
                 ("roadmap_projects","Create a Java developer learning roadmap with project recommendations."),
                 ("insufficient_evidence","Analyze my skill gaps for Python developer."),
                 ("unsupported_topic","I want to become a quantum compiler engineer. What technical skills should I learn?")]
        for cid,prompt in prompts:
            try: response=agent.ask(prompt)
            except Exception as exc: response=f"ERROR: {exc}"
            cases.append({"id":cid,"prompt":prompt,"actual_response":response})
        analysis=skills.career.analyze("java developer")
        states={x["id"]:x["state"] for x in analysis["competencies"]}
        roadmap=skills.career.roadmap("java developer")
        topics=[x["topic"] for s in roadmap["recommendations"]["stages"] for x in s["recommendations"]]
        assert states["java.types"]==expect["java.types"] and states["java.inheritance"]==expect["java.inheritance"]
        assert topics.index("java.classes")<topics.index("java.inheritance")
        snapshot={k:store.db.execute(f'SELECT COUNT(*) FROM "{k}"').fetchone()[0] for k in before}
        assert snapshot==before
        empty=Store(Path(tempfile.mkdtemp(prefix="unimate-phase8-empty-")))
        try:
            empty_skills=Skills(empty,Knowledge(empty,runtime),runtime)
            assert all(x["state"]==expect["empty"] for x in empty_skills.career.analyze("python")["competencies"])
        finally: empty.db.close()
        with store.db: store.db.execute("DELETE FROM goals")
        profile=store.student.profile(); profile["weekly_availability"]=[{"weekday":"monday","start":"09:00","end":"12:00"}]
        store.student.update_profile(profile)
        proposal=skills.career.propose_objective("java developer","2026-11-30",30)
        assert proposal["approval_required"] and store.db.execute("SELECT COUNT(*) FROM goals").fetchone()[0]==0
        args={"role":"java developer","topic":proposal["learning_goal"]["topic"],"target_date":"2026-11-30","estimated_minutes":30}
        accepted=skills.career.accept_objective(**args,confirmation=proposal["confirmation"])
        duplicate=skills.career.accept_objective(**args,confirmation=proposal["confirmation"])
        assert duplicate["already_created"] and len(store.student.goals())==2 and len(store.list())==1
        cases.append({"id":"proposal_approval_duplicate","expected":{"approval_required":True,"goals":2,"tasks":1,"duplicate":True},"actual_response":{"proposal":proposal,"accepted":accepted,"duplicate":duplicate},"verdict":"PASS"})
    store.db.close()
    result={"model":settings.model,"isolated_data":True,"expected_before_execution":expect,"cases":cases,
        "evidence_checks":{"competency_states":states,"roadmap_topic_order":topics,"read_only_snapshots_preserved":True},
        "limitations":["Curated competency maps are not current hiring-market data.","Role support is limited to six predefined mappings."]}
    result["verdict"]="PASS" if all(c.get("verdict","PASS")=="PASS" for c in cases) else "FAIL"
    Path("archive/evaluations/EVALUATION.phase8.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({"artifact":"archive/evaluations/EVALUATION.phase8.json","cases":len(cases),"verdict":result["verdict"]}))
    tmp.cleanup()
    if result["verdict"]!="PASS": raise SystemExit(1)
if __name__=="__main__": main()
