// Firebase web config for syncing devices. These values are not secret:
// firestore.rules and the sign-in are what keep the data private.
// Set this to null to keep everything on one device.
window.FIREBASE_CONFIG = {
  apiKey: "AIzaSyDCJzDLJ98iV-QzT8q-mI_bQLB08IoME-A",
  authDomain: "planner-17362.firebaseapp.com",
  projectId: "planner-17362",
  storageBucket: "planner-17362.firebasestorage.app",
  messagingSenderId: "450964893559",
  appId: "1:450964893559:web:358f81f22fc2279320fb72"
};

// Optional, for direct sync to Google Calendar. README.md has the steps. Not secret either.
window.GOOGLE_CLIENT_ID = "450964893559-u5q5fd3ebkotrcr11cnfi35r7cv3p31l.apps.googleusercontent.com";
