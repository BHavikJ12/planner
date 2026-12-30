# Planner

A static page. No build step, no server, no paid service.

`index.html` is the planner, `store.js` saves the data, `config.js` holds your sync settings, `firebase.js` is the bundled Firebase SDK (loaded only when sync is on), and `sw.js` lets it open offline.

Never commit `planner-data.json` or a downloaded backup. The repository is public and those files hold your tasks and people's names.

## 1. Put it online (GitHub Pages)

1. Create a **public** repository, for example `planner`.
2. Upload everything in this folder to the top level of the repository.
3. Open Settings > Pages. Under "Deploy from a branch" choose `main` and `/ (root)`, then save.
4. After a minute or two it is at `https://YOUR-USERNAME.github.io/planner/`.
5. Open it, press **Restore backup** at the bottom of Today and choose `planner-data.json`.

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

Press **Download backup** at the bottom of Today once a month. Without sync, clearing the browser's data deletes the planner, so back up more often.

## 3. Google Calendar (optional)

In **Week > Google Calendar**, choose which Google account each area goes to. **Download file** works straight away: import it in Google Calendar under Settings > Import and export.

For the **Sync** button you need a client ID, once:

1. At https://console.cloud.google.com, in the same project, enable the **Google Calendar API**.
2. Open **Google Auth Platform** (OAuth consent screen). Choose **External**, give it a name, and under **Audience** add every Google account you will sync as a **test user**.
3. Under **Clients**, create a client of type **Web application**. Add `https://YOUR-USERNAME.github.io` as an authorised JavaScript origin.
4. Put the client ID (it ends in `.apps.googleusercontent.com`) in `config.js`. Never add the client secret.

The planner makes its own calendar called Planner in each account and can only see and change that one.

## Tests

`tests/run.sh` runs everything in headless Firefox (needs python3, firefox and geckodriver).
