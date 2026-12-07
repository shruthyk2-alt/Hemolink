import React, { createContext, useContext, useState } from 'react';

const TRANSLATIONS = {
  en: {
    brand: 'HEMOLINK',
    tagline: 'Connecting Lives, One Donation at a Time.',
    navHome: 'Home',
    navDiscover: 'Discover',
    navRequests: 'My Requests',
    navCommunity: 'Community',
    navProfile: 'My Profile',
    getStarted: 'Get Started',
    signIn: 'Sign In',
    findDonors: 'Find Blood Donors',
    aftercareTitle: 'HEMOLINK AFTERCARE',
    aftercareSubtitle: 'Your health matters after every donation.',
    available: 'AVAILABLE',
    notAvailable: 'NOT AVAILABLE',
  },
  hi: {
    brand: 'HEMOLINK',
    tagline: 'हर रक्तदान से जुड़ता एक नया जीवन।',
    navHome: 'होम',
    navDiscover: 'खोजें',
    navRequests: 'अनुरोध',
    navCommunity: 'समुदाय',
    navProfile: 'मेरी प्रोफ़ाइल',
    getStarted: 'शुरू करें',
    signIn: 'साइन इन',
    findDonors: 'रक्तदाता खोजें',
    aftercareTitle: 'HEMOLINK आफ्टरकेयर',
    aftercareSubtitle: 'हर रक्तदान के बाद आपका स्वास्थ्य सर्वोपरि है।',
    available: 'उपलब्ध',
    notAvailable: 'उपलब्ध नहीं',
  },
};

const I18nContext = createContext(null);

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => localStorage.getItem('hemolink_lang') || 'en');

  const changeLanguage = (nextLang) => {
    if (TRANSLATIONS[nextLang]) {
      setLang(nextLang);
      localStorage.setItem('hemolink_lang', nextLang);
    }
  };

  const t = (key, fallback) => {
    const dict = TRANSLATIONS[lang] || TRANSLATIONS.en;
    return dict[key] || TRANSLATIONS.en[key] || fallback || key;
  };

  return (
    <I18nContext.Provider value={{ lang, changeLanguage, t, availableLanguages: Object.keys(TRANSLATIONS) }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  return useContext(I18nContext);
}
