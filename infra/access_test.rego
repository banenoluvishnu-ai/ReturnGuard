package returnguard
import rego.v1

test_scope if { allow with input as {"agent":"behavior","action":"score"} }
test_no_money if { not allow with input as {"agent":"governance","action":"refund"} }
test_no_impersonation if { not allow with input as {"agent":"planner","action":"resume"} }
