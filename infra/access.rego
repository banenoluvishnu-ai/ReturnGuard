package returnguard
import rego.v1

default allow := false
capabilities := {
 "quality": {"validate"}, "planner": {"plan"}, "intake": {"normalize","classify"},
 "policy": {"retrieve"}, "image": {"inspect","clip","detector"}, "behavior": {"score"},
 "decision": {"recommend"}, "critic": {"check"}, "explanation": {"explain","summarize"},
 "governance": {"route","resume"}
}
allow if { input.action in capabilities[input.agent] }
