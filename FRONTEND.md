# Ideas for the front end 

## What we want:

We want a web front end to be used by desktop/laptop users. In the future, perhaps a mobile app so keep
the design characteristics in mind.

Keep the command line version loosely coupled from the UI so the UI plays the simpler job 
of nicer visual presentation and mapping GUI events to back-end commands. It will also plays 
the role of being the medium for web deployment when we get there.

This app will first be used locally in localhost. The next step would be putting it on the web but only 
for acquaintances (e.g. members of my church) . The longer term use (if there is good reason) would 
be general use on the internet with scalability added.

## Features

### Users

User login so we can hold some personal configuration options. This requires some matching back end work.
There should be regular users, dev users and an admin account. Dev users (at least in dev mode) can discuss
technical details and have the agent do more and give more information. Regular users should not be 
exposed to technical including Claude's logging info (e.g. running tools etc).

### Personalization. 

We want to be able to personalize. For example, ability to influence the prompts concerning what is done, 
what texts should receive more focus and summary level (e.g. terce, regular, extended), whether to print 
the sources, visual characteristics like font size, color scheme etc.

### Storage of conversation for users seen only by that ussr. Privacy options.
This should include a "Personal Mode" where the conversation is not persisted beyond a session.
We also add an option to encrypt in personal model so that the conversation is stored encrypted and 
only readable by the user when encryption key is given (does their password work for this or does it 
need to be separate?) This needs to spelled out clearly with clear input on what we are promising 
and what we can't promise, such as how frontier models will react to certain information (e.g. admitting
to a crime etc., discussion on self-harm etc.), legal subpoena etc.

### Ability to add or suggest new sources
If the user suggests new texts we could add them with some restrictions. Licensing should be evaluated.
It might be the case that the user could add copyrighted material if they have permission for personal use.
This text would not be available to others. They could also choose to keep it personal to them even if 
license can support general use. Might start this off so that the admin must approved the source for general
use and the agent will automatically reject certain sources based on rules such as things having 
nothing to do with theology or license etc. So ingestion must be well defined pipeline that can be launched
dynamically.

### Feedback collection
We can start with the basic feedback box for making suggestions that the developers and AI dev agent can see.

## Longer term goals

### CI/CD: 
Not needed immediately but eventually

### Deployment strategy
Also not needed immediately but eventually. What the simplest place to start to handle a max of 10 or 12 
concurrent users? What's a better scaling strategy? Buy a domain eventually, host on the church website etc?

### Real native mobile app
In the mean time just give it a mobile browser layout when mobile is detected or asked for.

### experiment with the concept of dynamic, user driven custom feature development
This is where the user can ask for a personalized feature that is generated and made available in real time.
Obviously this needs a lot of thought to be safe and effective but keep it in mind. 

### A business strategy. Do we even want to do that?

## Visual characteristics

Main feature is just the chat box. Format the output nicely. This will be configurable as noted above.

Start simple. A light and dark theme. Should be flexible and configurable.

Will add more detailed looks later. 
Call the app Theo for now. 

Should have a format for mobile browsers. 

Widgets to support above features as needed. We can discuss or experiment with a few ideas.

### Technology

Start with SQLIte which we have now. Might add extension such as SQLite-vec (or whatever it is called)
to support vector search on embeddings when we add that. Possibly move to Postgres (or other) in the future if that
makes sense. Try to keep fairly agnostic/flexible to relational DB when it is easy to do. 

Frontend tech. Don't really care. React or VUE is fine but open to suggestions.

CI/CD: TBD

Vector search / RAG tech: TBD

Deployment and sclaing: Future, TBD

Backend logic: Python preferred to best mesh with current backend. 

Other?:

