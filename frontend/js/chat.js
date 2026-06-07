let socket = null;
let currentConversation = null;

// Initialize socket connection
function initSocket() {
    if (!currentUser) return;
    
    socket = io('http://localhost:5000');
    
    socket.on('connect', () => {
        console.log('Connected to chat server');
        socket.emit('join', { user_id: currentUser.id });
    });
    
    socket.on('new_message', (data) => {
        if (currentConversation && 
            (data.sender_id === currentConversation.other_user_id || 
             data.receiver_id === currentConversation.other_user_id)) {
            appendMessage(data, 'received');
        }
        loadConversations();
    });
    
    socket.on('user_typing', (data) => {
        if (data.user_id === currentConversation?.other_user_id) {
            showTypingIndicator(data.is_typing);
        }
    });
}

// Load conversations
async function loadConversations() {
    try {
        const response = await fetch(`${API_BASE_URL}/chat/conversations`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const conversations = await response.json();
        displayConversations(conversations);
        
    } catch (error) {
        console.error('Error loading conversations:', error);
    }
}

// Display conversations
function displayConversations(conversations) {
    const container = document.getElementById('conversationsList');
    
    if (conversations.length === 0) {
        container.innerHTML = '<p style="padding: 1rem;">No conversations yet. Start chatting with sellers!</p>';
        return;
    }
    
    container.innerHTML = conversations.map(conv => `
        <div class="conversation-item" onclick="selectConversation(${conv.other_user_id})">
            <div class="conversation-avatar">
                <i class="fas fa-user"></i>
            </div>
            <div class="conversation-info">
                <div class="conversation-name">${escapeHtml(conv.full_name)}</div>
                <div class="conversation-last-msg">${escapeHtml(conv.last_message || 'No messages yet')}</div>
            </div>
            ${conv.unread_count > 0 ? `<div class="unread-badge">${conv.unread_count}</div>` : ''}
        </div>
    `).join('');
}

// Select conversation
async function selectConversation(userId) {
    currentConversation = { other_user_id: userId };
    
    try {
        const response = await fetch(`${API_BASE_URL}/chat/messages/${userId}`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        const data = await response.json();
        
        currentConversation = {
            other_user_id: userId,
            ...data.other_user
        };
        
        displayChat(data.messages);
        document.getElementById('chatArea').style.display = 'flex';
        
        // Mark messages as read
        socket.emit('mark_read', {
            sender_id: userId,
            receiver_id: currentUser.id
        });
        
    } catch (error) {
        console.error('Error loading messages:', error);
    }
}

// Display chat
function displayChat(messages) {
    const header = document.getElementById('chatHeader');
    header.innerHTML = `
        <div class="conversation-avatar" style="width: 40px; height: 40px;">
            <i class="fas fa-user"></i>
        </div>
        <div>
            <strong>${escapeHtml(currentConversation.full_name)}</strong>
            ${currentConversation.is_verified ? '<i class="fas fa-check-circle verified-badge"></i>' : ''}
        </div>
    `;
    
    const messagesArea = document.getElementById('messagesArea');
    messagesArea.innerHTML = '';
    
    messages.reverse().forEach(msg => {
        appendMessage(msg, msg.sender_id === currentUser.id ? 'sent' : 'received');
    });
    
    messagesArea.scrollTop = messagesArea.scrollHeight;
}

// Append message
function appendMessage(message, type) {
    const messagesArea = document.getElementById('messagesArea');
    const time = new Date(message.created_at).toLocaleTimeString();
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}`;
    messageDiv.innerHTML = `
        <div class="message-content">${escapeHtml(message.message)}</div>
        <div class="message-time">${time}</div>
    `;
    
    messagesArea.appendChild(messageDiv);
    messagesArea.scrollTop = messagesArea.scrollHeight;
}

// Send message
async function sendMessage() {
    const input = document.getElementById('messageInput');
    const message = input.value.trim();
    
    if (!message || !currentConversation) return;
    
    const messageData = {
        sender_id: currentUser.id,
        receiver_id: currentConversation.other_user_id,
        message: message,
        product_id: null
    };
    
    socket.emit('send_message', messageData);
    
    // Add to UI immediately
    appendMessage({
        message: message,
        created_at: new Date().toISOString(),
        sender_id: currentUser.id
    }, 'sent');
    
    input.value = '';
}

// Typing indicator
let typingTimeout;
document.getElementById('messageInput')?.addEventListener('input', () => {
    if (!currentConversation) return;
    
    socket.emit('typing', {
        user_id: currentUser.id,
        receiver_id: currentConversation.other_user_id,
        is_typing: true
    });
    
    clearTimeout(typingTimeout);
    typingTimeout = setTimeout(() => {
        socket.emit('typing', {
            user_id: currentUser.id,
            receiver_id: currentConversation.other_user_id,
            is_typing: false
        });
    }, 1000);
});

// Show typing indicator
function showTypingIndicator(isTyping) {
    const header = document.getElementById('chatHeader');
    if (isTyping) {
        const typingSpan = document.createElement('small');
        typingSpan.id = 'typingIndicator';
        typingSpan.textContent = ' typing...';
        header.appendChild(typingSpan);
    } else {
        const indicator = document.getElementById('typingIndicator');
        if (indicator) indicator.remove();
    }
}

// Initialize chat
document.addEventListener('DOMContentLoaded', () => {
    if (currentUser) {
        initSocket();
        loadConversations();
        
        // Check URL params for direct chat
        const urlParams = new URLSearchParams(window.location.search);
        const userId = urlParams.get('user');
        if (userId) {
            setTimeout(() => selectConversation(parseInt(userId)), 1000);
        }
    }
});