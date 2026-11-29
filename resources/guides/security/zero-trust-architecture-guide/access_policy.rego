package zerotrust.access

# Deny by default: only explicit allows grant access.
default allow := false

# Admins may read production resources.
allow {
    input.user.role == "admin"
    input.action == "read"
    input.resource.environment == "production"
}

# Team members may update resources owned by their team,
# but only from a device that passes posture checks.
allow {
    input.user.team == input.resource.team
    input.action == "update"
    input.device.trust_score >= 0.8
}
