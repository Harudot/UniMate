"""Targeted rerun for the three Phase 8 HTTP-400 cases."""
import json, tempfile
from pathlib import Path
from unimate.agent import Agent
from unimate.knowledge import Knowledge
from unimate.runtime import Ollama, Settings
from unimate.skills import Skills
from unimate.store import Store

def seed(store):
    store.student.update_profile({"preferred_language":"java","programming_experience":"beginner",
        "career_goals":["Java developer"],"available_study_hours":5})
    with store.db:
        for topic,values in (("java.types",[(3,3),(3,3),(3,3)]),("java.inheritance",[(0,3),(0,3)])):
            for i,(earned,possible) in enumerate(values,1):
                store.student.append_event("assessment",topic,{"earned":earned,"possible":possible,
                    "correct":earned/possible>=.8,"date":f"2026-11-{20+i:02d}","quiz_id":f"{topic}-{i}",
                    "variant":i,"streak":i,"review_due":"2026-12-01"},"skill")

def main():
    base=Settings.load(); temp=tempfile.TemporaryDirectory(prefix="unimate-phase8-review-")
    settings=Settings(Path(temp.name),base.url,base.model,base.embedding,base.timeout)
    runtime=Ollama(settings); store=Store(settings.data); seed(store)
    skills=Skills(store,Knowledge(store,runtime),runtime); agent=Agent(skills)
    expected={
      "skill_gap":["Java Developer","java.types","demonstrated","java.inheritance","not_yet_demonstrated"],
      "roadmap_projects":["Java Developer","java.classes","java.inheritance","Build a tested command-line Java application."],
      "insufficient_evidence":["Python Developer","insufficient_evidence","Missing records are insufficient evidence"]}
    prompts={"skill_gap":"Analyze my skill gaps for Java developer.",
      "roadmap_projects":"Create a Java developer learning roadmap with project recommendations.",
      "insufficient_evidence":"Analyze my skill gaps for Python developer."}
    cases=[]
    for key,prompt in prompts.items():
        response=agent.ask(prompt)
        checks={value:value in response for value in expected[key]}
        clean="HTTP 400" not in response and "Remaining action could not finish" not in response
        cases.append({"id":key,"prompt":prompt,"expected_fragments":expected[key],
                      "actual_response":response,"checks":checks,"no_followup_error":clean,
                      "verdict":"PASS" if clean and all(checks.values()) else "FAIL"})
    result={"model":settings.model,"original_artifact":"archive/evaluations/EVALUATION.phase8.json",
      "root_cause":"Analyze career prompts were misclassified as pending CSV analysis, and the model could also set continue_plan after a complete roadmap. Either path caused an unnecessary second chat request with large tool output, which Ollama rejected with HTTP 400.",
      "correction":"CSV read intent now requires CSV-specific wording; career_gap and career_roadmap are terminal deterministic tools and ignore continue_plan.",
      "second_model_call_required":False,"cases":cases,
      "verdict":"PASS" if all(c["verdict"]=="PASS" for c in cases) else "FAIL"}
    Path("archive/evaluations/EVALUATION.phase8-reviewed.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    store.db.close(); temp.cleanup()
    print(json.dumps({"artifact":"archive/evaluations/EVALUATION.phase8-reviewed.json","verdict":result["verdict"],"cases":len(cases)}))
    if result["verdict"]!="PASS": raise SystemExit(1)
if __name__=="__main__": main()
