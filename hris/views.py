from django.shortcuts import render
from . import logic


def upload_view(request):
    context = {}

    if request.method == 'POST' and request.FILES.get('csv_file'):
        uploaded_file = request.FILES['csv_file']
        try:
            result = logic.analyze(uploaded_file)
            context['result'] = result
        except Exception as e:
            context['error'] = f"Could not process file: {e}"

    return render(request, 'hris/upload.html', context)