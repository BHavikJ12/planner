# Semester planner

A static page. No build step, no server, no paid service.

`index.html` is the planner, `store.js` saves the data, `config.js` holds your sync settings, `firebase.js` is the bundled Firebase SDK (loaded only when sync is on), and `sw.js` lets it open offline.

Never commit `planner-data.json` or a downloaded backup. The repository is public and those files hold your tasks and people's names.

## 1. Put it online (GitHub Pages)

1. Create a **public** repository, for example `semester-planner`.
2. Upload everything in this folder to the top level of the repository.
3. Open Settings > Pages. Under "Deploy from a branch" choose `main` and `/ (root)`, then save.
4. After a minute or two it is at `https://YOUR-USERNAME.github.io/semester-planner/`.
5. Open it, press **Restore backup** and choose `planner-data.json`.

At this point it works, but each device keeps its own separate data.

## 2. Sync phone and laptop (Firebase, no card needed)

Menu names in the Firebase console move around now and then.

1. At https://console.firebase.google.com create a project. Stay on the **Spark** plan.
2. Open **Firestore Database** and create a database (Standard edition, production mode, a region near you such as Mumbai).
3. In its **Rules** tab replace everything with the contents of `firestore.rules` and publish. This is what keeps your data private, so don't skip it.
4. Open **Authentication**, turn on **Email/Password**, then under **Users** add one user with your email and a new strong password.
5. In **Project settings > Your apps** add a web app and copy its `firebaseConfig` object.
6. In `config.js` replace `null` with that object:

   ```js
   window.FIREBASE_CONFIG = { apiKey: "...", authDomain: "...", projectId: "...", appId: "..." };
   ```

7. Commit. Open the page, sign in, and restore `planner-data.json` once, on one device. On the other device, only sign in.

The config object is not a password. Firebase treats it as public, and the rules in step 3 do the protecting.

## On your phone

Open the address in the browser and choose "Add to Home screen". It then opens like an app, also without internet.

## Backups

Press **Download backup** once a month. Without sync, clearing the browser's data deletes the planner, so back up more often.
