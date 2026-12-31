#update app.py to the way its suppose to be
#prev was just a temporary code bec i didnt have auth.py, init.py and models.py

from webapp import create_app

#initialise the app for grandvista
app = create_app()

#to run the app
if __name__ == '__main__':
    app.run(
        host = "127.0.0.1",
        port = 5000,
        debug = True
    )
    