# Módulo devices

Consulta de dispositivos Bluetooth, USB e de áudio.

```bash
rice devices list
rice devices usb
rice devices audio
rice devices bluetooth status
rice devices bluetooth devices
rice devices bluetooth scan --seconds 10
rice devices bluetooth info ENDEREÇO
rice devices bluetooth pair ENDEREÇO
rice devices bluetooth connect ENDEREÇO
rice devices bluetooth disconnect ENDEREÇO
rice devices bluetooth trust ENDEREÇO
rice devices bluetooth remove ENDEREÇO
rice devices bluetooth power on
```

Pareamento e remoção exigem confirmação. Nenhum dispositivo é pareado ou conectado automaticamente.

Quando o serviço `bluetooth` está inativo, o `bluetoothctl` não é chamado, porque pode ficar sem resposta. O comando informa a indisponibilidade.

O módulo não monta discos e não implementa gerenciador de arquivos.
