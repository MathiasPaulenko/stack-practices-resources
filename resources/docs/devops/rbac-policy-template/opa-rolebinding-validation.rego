package k8srequiredrolebindings

violation[{"msg": msg}] {
  input.review.object.roleRef.name == input.parameters.forbiddenRoles[_]
  subject := input.review.object.subjects[_]
  not subject_allowed(subject)
  msg := sprintf("%v cannot be bound to %v", [input.review.object.roleRef.name, subject.name])
}

subject_allowed(subject) {
  subject.kind == "Group"
  subject.name == input.parameters.allowedGroups[_]
}
