from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv
import requests
import smtplib
import json
import random
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# Cargar variables de entorno
load_dotenv()

app = Flask(__name__)
CORS(app)  # Habilita CORS

# Datos de conexión a Odoo (desde .env)
ODOO_URL = os.getenv("ODOO_URL")
DB_NAME = os.getenv("DB_NAME")
USER = int(os.getenv("ODOO_USER"))
PASSWORD = os.getenv("ODOO_PASSWORD")

# Configuración del servidor de correo (desde .env)
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = int(os.getenv("SMTP_PORT"))
EMAIL_SENDER = os.getenv("EMAIL_SENDER")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
EMAIL_PROVEEDOR = os.getenv("EMAIL_PROVEEDOR")

# Archivo donde se guardarán los pedidos
PEDIDOS_FILE = os.getenv("PEDIDOS_FILE")

# Cargar pedidos existentes o inicializar la lista
if os.path.exists(PEDIDOS_FILE):
    with open(PEDIDOS_FILE, "r") as f:
        pedidos = json.load(f)
else:
    pedidos = []

# Función para generar un estado aleatorio
def generar_estado():
    estados = ["Entregado", "Preparando", "Cancelado"]
    return random.choice(estados)

@app.route("/odoo_productos", methods=["GET"])
def obtener_productos():
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {
            "service": "object",
            "method": "execute_kw",
            "args": [
                DB_NAME,
                USER,
                PASSWORD,
                "product.product",
                "search_read",
                [],
                {"fields": ["name", "list_price", "qty_available"]}
            ],
        },
        "id": 1,
    }
    response = requests.post(ODOO_URL, json=payload)
    return jsonify(response.json())

@app.route("/enviar_correo", methods=["POST"])
def enviar_correo():
    try:
        global pedidos
        data = request.json
        productos = data.get("productos", [])

        numero_pedido = len(pedidos) + 1
        numero_guia = random.randint(100000, 999999)

        # Construir el contenido del correo
        email_html = """
        <html>
        <body>
            <h3>Pedido de Materiales</h3>
            <p>Estimado proveedor,</p>
            <p>Adjunto la solicitud de materiales para la tienda:</p>
            <table border="1" cellpadding="5" cellspacing="0" style="width:100%; border-collapse: collapse;">
                <thead>
                    <tr>
                        <th>Producto</th>
                        <th>Cantidad</th>
                        <th>Precio Unitario</th>
                        <th>Total</th>
                    </tr>
                </thead>
                <tbody>
        """

        total_pedido = 0
        for p in productos:
            total = int(p["cantidad"]) * float(p["precio"])
            total_pedido += total
            email_html += f"""
                <tr>
                    <td>{p["nombre"]}</td>
                    <td>{p["cantidad"]}</td>
                    <td>${p["precio"]}</td>
                    <td>${total:.2f}</td>
                </tr>
            """

        email_html += f"""
                </tbody>
            </table>
            <p><strong>Total del pedido: ${total_pedido:.2f}</strong></p>
            <p>Por favor, confirme la disponibilidad y tiempos de entrega.</p>
            <p>Saludos cordiales.</p>
        </body>
        </html>
        """

        # Enviar correo
        msg = MIMEMultipart()
        msg["From"] = EMAIL_SENDER
        msg["To"] = EMAIL_PROVEEDOR
        msg["Subject"] = "Pedido de Materiales"
        msg.attach(MIMEText(email_html, "html"))

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.sendmail(EMAIL_SENDER, EMAIL_PROVEEDOR, msg.as_string())

        # Guardar pedido
        pedido = {
            "numero_pedido": numero_pedido,
            "proveedor": EMAIL_PROVEEDOR,
            "productos": productos,
            "numero_guia": numero_guia,
            "estado": generar_estado(),
            "total": total_pedido
        }

        pedidos.append(pedido)
        with open(PEDIDOS_FILE, "w") as f:
            json.dump(pedidos, f, indent=4)

        return jsonify({"mensaje": "Correo enviado y pedido registrado correctamente"}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/obtener_pedidos", methods=["GET"])
def obtener_pedidos():
    try:
        with open(PEDIDOS_FILE, "r") as f:
            pedidos = json.load(f)
        return jsonify(pedidos)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(port=5000)
