// Derived from KWin's login effect (GPL-2.0-or-later)
"use strict";

var ichorLogin = {
    isLoginSplash: function (window) {
        return window.windowClass === "ksplashqml ksplashqml";
    },
    closed: function (window) {
        if (!ichorLogin.isLoginSplash(window)) {
            return;
        }
        animate({
            window: window,
            duration: @FADE_MS@,
            type: Effect.Opacity,
            from: 1.0,
            to: 0.0
        });
    },
    init: function () {
        effects.windowClosed.connect(ichorLogin.closed);
    }
};
ichorLogin.init();
