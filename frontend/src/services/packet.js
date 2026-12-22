const HEADER_SIZE = 13;

export function packPacket(modality, payloadArrayBuffer) {
    const payloadLength = payloadArrayBuffer.byteLength;
    const buffer = new ArrayBuffer(HEADER_SIZE + payloadLength);
    const view = new DataView(buffer);
    
    // Byte 0: Modality (0x01: Video, 0x02: Audio, 0x03: Control)
    view.setUint8(0, modality);
    
    // Bytes 1-8: Timestamp uint64 ms
    const now = Date.now();
    const high = Math.floor(now / 0x100000000);
    const low = now % 0x100000000;
    view.setUint32(1, high, false);
    view.setUint32(5, low, false);
    
    // Bytes 9-12: Payload length uint32
    view.setUint32(9, payloadLength, false);
    
    // Copy payload bytes into buffer starting at offset 13
    const uint8View = new Uint8Array(buffer);
    uint8View.set(new Uint8Array(payloadArrayBuffer), HEADER_SIZE);
    
    return buffer;
  }
