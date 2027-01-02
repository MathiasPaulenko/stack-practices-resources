// Explain-plan reading helpers used by the guide.
// Run with mongosh after creating the collection and candidate indexes.

function stageNames(node, names = []) {
  if (Array.isArray(node)) {
    node.forEach((child) => stageNames(child, names));
    return names;
  }
  if (node && typeof node === "object") {
    if (node.stage) names.push(node.stage);
    ["inputStage", "inputStages", "thenStage", "elseStage", "outerStage", "innerStage"]
      .filter((key) => node[key])
      .forEach((key) => stageNames(node[key], names));
  }
  return names;
}

function summarizeExplain(explain) {
  const stages = stageNames(explain.queryPlanner.winningPlan);
  return {
    stagePath: stages.join(" -> "),
    keys: explain.executionStats.totalKeysExamined,
    docs: explain.executionStats.totalDocsExamined,
    returned: explain.executionStats.nReturned,
    millis: explain.executionStats.executionTimeMillis,
  };
}

const esrExplain = db.orders.find({
  status: "paid",
  total: { $gte: 700 }
}).sort({ createdAt: -1 }).limit(200).hint("esr_status_created_total").explain("executionStats");

printjson(summarizeExplain(esrExplain));
