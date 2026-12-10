// Custom commands shared by every spec.

/** Logs a numbered step to the Cypress command log AND to logs/cypress-run.log. */
Cypress.Commands.add("step", (message) => {
  cy.log(`**STEP** ${message}`);
  cy.task("log", `STEP  ${message}`, { log: false });
});

Cypress.Commands.add("note", (message) => {
  cy.log(`_observed:_ ${message}`);
  cy.task("log", `NOTE  ${message}`, { log: false });
});

/** data-testid selector helper: cy.tid("login-email") */
Cypress.Commands.add("tid", (id, options) => cy.get(`[data-testid="${id}"]`, options));

/** Sign in through the real login form (this is part of the journey under test). */
Cypress.Commands.add("signInThroughUi", (email, password) => {
  cy.visit("/");
  cy.tid("login-form").should("be.visible");
  cy.tid("login-email").clear().type(email);
  cy.tid("login-password").clear().type(password, { log: false });
  cy.tid("login-submit").click();
});

// A failing assertion must show the failure, not be hidden by uncaught-exception noise from the 3D scene.
Cypress.on("uncaught:exception", (err) => {
  // WebGL context warnings can surface as exceptions on GPU-less CI machines; everything else still fails the test.
  return !/WebGL|THREE\./i.test(err.message);
});
