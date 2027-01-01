document.addEventListener('DOMContentLoaded', function() {
    const dataContainer = document.getElementById('chartData');
    
    // Парсим данные из атрибутов (превращаем строки обратно в массивы)
    const labels = JSON.parse(dataContainer.getAttribute('data-labels'));
    const salesData = JSON.parse(dataContainer.getAttribute('data-sales'));
    const revenueData = JSON.parse(dataContainer.getAttribute('data-revenue'));

    const ctx = document.getElementById('salesChart').getContext('2d');
    
    new Chart(ctx, {
        type: 'bar', 
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Продано билетов',
                    data: salesData,
                    backgroundColor: 'rgba(54, 162, 235, 0.6)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 1,
                    yAxisID: 'y', // Привязка к левой оси
                },
                {
                    label: 'Выручка ($)',
                    data: revenueData,
                    type: 'line', // Комбинируем: бары + линия
                    borderColor: 'rgba(255, 99, 132, 1)',
                    backgroundColor: 'transparent',
                    borderWidth: 3,
                    tension: 0.3, // Скругление линии
                    yAxisID: 'y1', // Привязка к правой оси
                }
            ]
        },
        options: {
            responsive: true,
            scales: {
                y: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    title: { display: true, text: 'Кол-во билетов' }
                },
                y1: {
                    type: 'linear',
                    display: true,
                    position: 'right',
                    grid: { drawOnChartArea: false }, // Чтобы сетки не накладывались
                    title: { display: true, text: 'Выручка' }
                }
            },
            plugins: {
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    padding: 12
                }
            }
        }
    });
});