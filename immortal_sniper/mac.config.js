module.exports = {
  apps: [{
    name: "quant-lab",
    script: "./app.py",
    cwd: "./quant_lab",
    interpreter: "python3",
    // 🛑 Matikan autorestart sesuai permintaan (start manual setelah reboot)
    autorestart: false,
    time: true
  },
  {
    name: "cross-coin-daemon",
    script: "./cross_coin_daemon.py",
    cwd: "./quant_lab",
    interpreter: "python3",
    // 🛑 Matikan autorestart sesuai permintaan (start manual setelah reboot)
    autorestart: false,
    time: true
  }]
};
