module.exports = {
  apps: [{
    name: "immortal-sniper",
    script: "./immortal_sniper.py",
    interpreter: "python3",
    // 🔄 Auto restart selalu aktif
    autorestart: true,
    
    // 📝 Logging ke folder PM2 default (Bisa dicek via pm2 logs)
    time: true
  }]
};
