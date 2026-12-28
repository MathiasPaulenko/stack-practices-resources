/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: "domain-no-infra",
      comment: "DIP: the domain must not depend on infrastructure",
      severity: "error",
      from: { path: "^src/domain" },
      to: { path: "^src/infra" },
    },
  ],
  options: {
    tsPreCompilationDeps: true,
  },
};
