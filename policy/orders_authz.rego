package orders_authz

import rego.v1

# Từ chối mặc định: chỉ cho phép khi mọi điều kiện trong reason đều đạt.
default allow := false

# Thứ tự lý do giống PDP Python (docs/POLICY.md). Dùng `not x == y` thay cho `x != y`
# để trường thiếu (undefined) vẫn bị từ chối thay vì lọt sang nhánh sau.
reason := "UNKNOWN_PRINCIPAL" if {
	not known_principal
} else := "ROLE_DENIED" if {
	not input.principal.role == "agent"
} else := "ACTION_DENIED" if {
	not input.request.action == "read"
} else := "RESOURCE_DENIED" if {
	not input.request.resource == "orders_agent"
} else := "REGION_DENIED" if {
	not region_matches
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

# Vùng lấy từ principal tin cậy trong registry, chỉ công bố khi cho phép.
region := input.principal.region if allow

known_principal if {
	is_string(input.principal.principal_id)
	input.principal.principal_id == input.request.principal_id
}

region_matches if {
	is_string(input.principal.region)
	input.principal.region != ""
	input.request.region == input.principal.region
}
