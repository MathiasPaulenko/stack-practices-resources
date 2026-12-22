module.exports = {
  async up(queryInterface, Sequelize) {
    await queryInterface.addColumn('users', 'status', {
      type: Sequelize.STRING(20),
      allowNull: true,
    });

    await queryInterface.sequelize.query(
      "UPDATE users SET status = 'active' WHERE status IS NULL"
    );

    await queryInterface.changeColumn('users', 'status', {
      type: Sequelize.STRING(20),
      allowNull: false,
    });

    await queryInterface.addConstraint('users', {
      fields: ['status'],
      type: 'check',
      name: 'users_status_check',
      where: {
        status: ['active', 'disabled'],
      },
    });
  },

  async down(queryInterface) {
    await queryInterface.removeConstraint('users', 'users_status_check');
    await queryInterface.removeColumn('users', 'status');
  },
};
